from django.urls import path
from .views import getStudents, manageStudents, archiveStudents, editStudent, getTeachers, manageTeachers, archiveTeachers, editTeacher

app_name = "students"

urlpatterns = [
    path("students/autocomplete", getStudents, name="studentAutocomplete"),
    path("students/manageStudents", manageStudents, name="manageStudents"),
    path("students/archive", archiveStudents, name="archiveStudents"),
    path("students/edit/<int:studentID>", editStudent, name="editStudent"),
    path("students/autocompleteTeacher", getTeachers, name="teacherAutocomplete"),
    path("students/manageTeachers", manageTeachers, name="manageTeachers"),
    path("students/archiveTeacher", archiveTeachers, name="archiveTeachers"),
    path("students/editTeacher/<int:teacherID>", editTeacher, name="editTeacher"),
]
