from django.shortcuts import render, get_object_or_404
from django.db.models import F, Q
from django.core.exceptions import ValidationError
from rest_framework import status, viewsets
from rest_framework.response import Response
from rest_framework.decorators import action
from django.db.models.deletion import ProtectedError

from common.apiPermissions import ReadOnly

from .serializers import StateSerializer, EventSerializer, SummaryEventSerializer

from events.models import Event, Year
from regions.models import State
from regions.utils import getCountryForRequest
# from publicwebsite.models import CommitteeMember

import datetime

class NestedSerializerActionMinxin:
    def nestedSerializer(self, queryset, serializerClass):
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = serializerClass(page, many=True, context={'request': self.request})
            return self.get_paginated_response(serializer.data)

        serializer = serializerClass(queryset, many=True, context={'request': self.request})
        return Response(serializer.data)

# *****Regions*****

class StateViewSet(viewsets.ReadOnlyModelViewSet, NestedSerializerActionMinxin):
    lookup_field = 'abbreviation__iexact'
    lookup_url_kwarg = 'abbreviation'
    queryset = State.objects.filter(typeWebsite=True).order_by('id')
    serializer_class = StateSerializer

    permission_classes = (ReadOnly,)

    def get_queryset(self):
        return super().get_queryset().filter(country=getCountryForRequest(self.request))

    def eventsBaseQueryset(self, abbreviation, includeGlobal=False):
        country = getCountryForRequest(self.request)
        state = get_object_or_404(State, abbreviation__iexact=abbreviation, typeWebsite=True, country=country)
        displayEventsOnWebsiteYears = Year.objects.filter(country=country, displayEventsOnWebsite=True).values_list('year', flat=True)
        events = Event.objects.filter(state__country=country, status='published', year__in=displayEventsOnWebsiteYears)

        if state.typeCountryWide:
            return events.filter(Q(countryWide=True) | Q(countryWide=False, state=state))
        elif includeGlobal:
            return events.filter(Q(countryWide=True) | Q(state=state) | Q(state__typeCountryWide=True))
        else:
            return events.filter(countryWide=False, state=state)

    def upcomingEventsQueryset(self, abbreviation, includeGlobal):
        return self.eventsBaseQueryset(abbreviation, includeGlobal).filter(Q(startDate__gte=datetime.datetime.today())|Q(startDate=None)).order_by('startDate')
    
    def pastEventsQueryset(self, abbreviation, includeGlobal):
        return self.eventsBaseQueryset(abbreviation, includeGlobal).filter(startDate__lt=datetime.datetime.today()).order_by('-startDate')

    # Summary event endpoint
    # Returns all events (past and upcoming) from years with displayEventsOnWebsite=True
    # Includes all published competitions and workshops
    # Fewer fields returned, uses summary serializer
    @action(detail=True)
    def allEvents(self, request, abbreviation=None):
        includeGlobal = request.GET.get('includeGlobal', False)
        queryset = self.eventsBaseQueryset(abbreviation, includeGlobal).order_by('startDate')
        return self.nestedSerializer(queryset, SummaryEventSerializer)

    # Detailed event endpoint
    @action(detail=True)
    def allEventsDetailed(self, request, abbreviation=None):
        includeGlobal = request.GET.get('includeGlobal', False)
        queryset = self.eventsBaseQueryset(abbreviation, includeGlobal).order_by('startDate')
        return self.nestedSerializer(queryset, EventSerializer)

    # Upcoming events

    @action(detail=True)
    def upcomingEvents(self, request, abbreviation=None):
        includeGlobal = request.GET.get('includeGlobal', False)
        queryset = self.upcomingEventsQueryset(abbreviation, includeGlobal)
        return self.nestedSerializer(queryset, EventSerializer)

    @action(detail=True)
    def upcomingCompetitions(self, request, abbreviation=None):
        includeGlobal = request.GET.get('includeGlobal', False)
        queryset = self.upcomingEventsQueryset(abbreviation, includeGlobal).filter(eventType = 'competition')
        return self.nestedSerializer(queryset, EventSerializer)

    @action(detail=True)
    def upcomingWorkshops(self, request, abbreviation=None):
        includeGlobal = request.GET.get('includeGlobal', False)
        queryset = self.upcomingEventsQueryset(abbreviation, includeGlobal).filter(eventType = 'workshop')
        return self.nestedSerializer(queryset, EventSerializer)

    # Past events

    @action(detail=True)
    def pastEvents(self, request, abbreviation=None):
        includeGlobal = request.GET.get('includeGlobal', False)
        queryset = self.pastEventsQueryset(abbreviation, includeGlobal)
        return self.nestedSerializer(queryset, EventSerializer)

    @action(detail=True)
    def pastCompetitions(self, request, abbreviation=None):
        includeGlobal = request.GET.get('includeGlobal', False)
        queryset = self.pastEventsQueryset(abbreviation, includeGlobal).filter(eventType = 'competition')
        return self.nestedSerializer(queryset, EventSerializer)

    @action(detail=True)
    def pastWorkshops(self, request, abbreviation=None):
        includeGlobal = request.GET.get('includeGlobal', False)
        queryset = self.pastEventsQueryset(abbreviation, includeGlobal).filter(eventType = 'workshop')
        return self.nestedSerializer(queryset, EventSerializer)

    # @action(detail=True)
    # def committeeMembers(self, request, pk=None):
    #     state = get_object_or_404(State, pk=pk, typeWebsite=True)
    #     queryset = CommitteeMember.objects.filter(state=state).order_by('id')
    #     return self.nestedSerializer(queryset, CommitteeMemberSerializer)
