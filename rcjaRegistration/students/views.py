from django.http import JsonResponse, request
from django.contrib.auth.decorators import login_required
from django.http.request import HttpRequest
from django.shortcuts import render
from django.db.models import Value as V
from django.db.models import QuerySet
from django.db.models.functions import Concat
from django.shortcuts import render, get_object_or_404, redirect
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.urls import reverse

from datetime import datetime

from .models import Student, Teacher
from .forms import NewStudentForm, NewTeacherForm, EditStudentForm, EditTeacherForm
from schools.models import SchoolAdministrator
from users.models import User

def mentorPermission(person: Student|Teacher, mentor: User) -> bool:
    school = mentor.currentlySelectedSchool
    if school is not None:
        return person.school == school
    elif person.studentType: # Is a student
        return Student.objects.get(pk=person.pk).mentorUser == mentor
    else:
        return Teacher.objects.get(pk=person.pk).login == mentor
    return False

def getAllStudents(user) -> QuerySet:
    school = user.currentlySelectedSchool
    if school is not None:
        return (
            Student.objects.annotate(name=Concat("firstName", V(" "), "lastName"))
            .filter(school=school)
            .exclude(archive=True)
        )
    else:
        return (
            Student.objects.annotate(name=Concat("firstName", V(" "), "lastName"))
            .filter(mentorUser=user)
            .exclude(archive=True)
        )

@login_required
def getStudents(request):
    query = request.GET.get("q", "")
    students = getAllStudents(request.user).filter(name__startswith=query)
    results = [{"id": student.pk, "name": str(student)} for student in students]
    return JsonResponse(results, safe=False)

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

    if not mentorPermission(editing, request.user):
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


def getAllTeachers(user) -> QuerySet:
    school = user.currentlySelectedSchool
    if school is not None:
        return (
            Teacher.objects.annotate(name=Concat("firstName", V(" "), "lastName"))
            .filter(school=school)
            .exclude(archive=True)
        )
    else:
        return (
            Teacher.objects.annotate(name=Concat("firstName", V(" "), "lastName"))
            .filter(login=user)
            .exclude(archive=True)
        )

@login_required
def getTeachers(request):
    query = request.GET.get("q", "")
    teachers = getAllTeachers(request.user).filter(name__startswith=query)
    results = [{"id": student.pk, "name": str(student)} for student in teachers]
    return JsonResponse(results, safe=False)

@login_required
def editTeacher(request: HttpRequest, teacherID: int) -> HttpResponse:
    teacher = get_object_or_404(Teacher, pk=teacherID)
    if not mentorPermission(teacher, request.user):
        raise PermissionDenied("You are not an administrator of this teacher")

    if request.method == "POST":
        form = EditTeacherForm(request.POST, user=request.user, instance=teacher)
        if form.is_valid():
            form.save()
            return redirect(reverse('students:manageTeachers'))
    else:
        form = EditTeacherForm(user=request.user, instance=teacher)

    return render(request, "students/editTeacher.html", context = {"form": form})


@login_required
def archiveTeachers(request: HttpRequest):
    teacherId = 0
    try:
        teacherId = int(request.GET.get("teacher", ""))
    except ValueError:
        return JsonResponse([False], safe=False)
    editing = None
    try:
        editing = Teacher.objects.get(pk=teacherId)
    except (Teacher.DoesNotExist, Teacher.MultipleObjectsReturned):
        print("Problem finding teacher")
        return JsonResponse([False], safe=False)
    if not mentorPermission(editing, request.user):
        return JsonResponse([False], safe=False)
    editing.archive = True
    editing.save()
    return JsonResponse([True], safe=False)

@login_required
def manageTeachers(request: HttpRequest):
    resetForm = True
    if request.method == "POST":
        resetForm = False
        form = NewTeacherForm(request.POST, user=request.user)
        if form.is_valid():
            form.save()
            resetForm = True
    if resetForm:
        form = NewTeacherForm(user=request.user)

    if request.user.currentlySelectedSchool is not None:
        teachers = (
            Teacher.objects.filter(school=request.user.currentlySelectedSchool)
            .order_by("firstName", "lastName")
            .exclude(archive=True)
        )
        archived_teachers = (
            Teacher.objects.filter(school=request.user.currentlySelectedSchool)
            .order_by("firstName", "lastName")
            .exclude(archive=False)
        )
    else:
        teachers = []
        archived_teachers = []

    return render(
        request,
        "students/manageTeachers.html",
        {
            "form": form,
            "teachers": teachers,
            "archived_teachers": archived_teachers,
        },
    )
