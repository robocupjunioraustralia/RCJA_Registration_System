from django.http import JsonResponse, request
from django.contrib.auth.decorators import login_required
from django.http.request import HttpRequest
from django.shortcuts import render
from django.db.models import Value as V
from django.db.models.functions import Concat
from django.shortcuts import render, get_object_or_404, redirect
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.urls import reverse

from datetime import datetime

from .models import Student
from .forms import NewStudentForm, EditStudentForm
from schools.models import SchoolAdministrator
from users.models import User

def mentorPermission(student: Student, mentor: User) -> bool:
    school = mentor.currentlySelectedSchool
    if school is not None:
        return student.school == school
    else:
        return student.mentorUser == mentor

@login_required
def getStudents(request):
    query = request.GET.get("q", "")
    school = request.user.currentlySelectedSchool
    if school is not None:
        students = (
            Student.objects.annotate(name=Concat("firstName", V(" "), "lastName"))
            .filter(school=school)
            .filter(name__startswith=query)
            .exclude(archive=True)
        )
    else:
        students = (
            Student.objects.annotate(name=Concat("firstName", V(" "), "lastName"))
            .filter(mentorUser=request.user)
            .filter(name__startswith=query)
            .exclude(archive=True)
        )
    results = [{"id": student.pk, "name": str(student)} for student in students]
    return JsonResponse(results, safe=False)


@login_required
def searchStudents(request: HttpRequest):
    info = request.method
    if request.method == "POST":
        info += " " + str(request.POST)
    return render(request, "students/selectStandalone.html", context={"studentForm": 0, "info": info})

@login_required
def editStudent(request: HttpRequest, studentID: int) -> HttpResponse:
    student = get_object_or_404(Student, pk=studentID)
    if not mentorPermission(student, request.user):
        raise PermissionDenied("You are not an administrator of this student")

    if request.method == "POST":
        form = EditStudentForm(request.POST, user=request.user, instance=student)
        if form.is_valid():
            form.save()
            return redirect(reverse('students:manageStudents'))
    else:
        form = EditStudentForm(user=request.user, instance=student)

    return render(request, "students/editStudent.html", context = {"form": form})


@login_required
def archiveStudents(request: HttpRequest):
    studentId = 0
    try:
        studentId = int(request.GET.get("student", ""))
    except ValueError:
        return JsonResponse([False], safe=False)
    editing = None
    try:
        editing = Student.objects.get(pk=studentId)
    except (Student.DoesNotExist, Student.MultipleObjectsReturned):
        return JsonResponse([False], safe=False)

    if mentorPermission(editing, request.user):
        return JsonResponse([False], safe=False)
    editing.archive = True
    editing.save()
    return JsonResponse([True], safe=False)

@login_required
def manageStudents(request: HttpRequest):
    resetForm = True
    if request.method == "POST":
        resetForm = False
        form = NewStudentForm(request.POST, user=request.user)
        if form.is_valid():
            form.save()
            resetForm = True
    if resetForm:
        form = NewStudentForm(user=request.user)

    if request.user.currentlySelectedSchool is not None:
        students = (
            Student.objects.filter(school=request.user.currentlySelectedSchool)
            .order_by("-graduationYear", "firstName", "lastName")
            .exclude(archive=True)
        )
        archived_students = (
            Student.objects.filter(school=request.user.currentlySelectedSchool)
            .order_by("-graduationYear", "firstName", "lastName")
            .exclude(archive=False)
        )
    else:
        students = (
            Student.objects.filter(mentorUser=request.user)
            .order_by("-graduationYear", "firstName", "lastName")
            .exclude(archive=True)
        )
        archived_students = (
            Student.objects.filter(mentorUser=request.user)
            .order_by("-graduationYear", "firstName", "lastName")
            .exclude(archive=False)
        )

    return render(
        request,
        "students/manageStudents.html",
        {
            "form": form,
            "students": students,
            "year": datetime.now().year,
            "archived_students": archived_students,
        },
    )
