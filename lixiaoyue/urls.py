from django.urls import path

from . import views

app_name = "lixiaoyue"

urlpatterns = [

    path('api/schoolClass/myClassList/',views.myClassList,name='myClassList'),
    path('api/myClassListGet/',views.myClassListGet,name='myClassListGet'),
    path('api/myClassListGetStudent/',views.myClassListGetStudent,name='myClassListGetStudent'),
    path('api/myClassListCreate/',views.myClassListCreate,name='myClassListCreate'),
    path('api/myClassListGetId/',views.myClassListGetId,name='myClassListGetId'),


    path('api/courseCreate/', views.courseCreate ,name='courseCreate'),
    path('api/courseGet/', views.courseGet ,name='courseGet'),
    path('api/courseDelete/', views.courseDelete ,name='courseDelete'),
    path('api/courseUpdate/', views.courseUpdate ,name='courseUpdate'),


    path('api/course/list/',views.courseList,name='courseList'),



    path('api/application/list/',views.applicationList,name='applicationList'),
    path('api/applicationHandle/',views.applicationHandle,name='applicationHandle'),
    path('api/applicationGet/',views.applicationGet,name='applicationGet'),


    path('api/homework/list/',views.homeworkList,name='homeworkList'),
    path('api/homeworkCreate/',views.homeworkCreate,name='homeworkCreate'),
    path('api/homeworkDelete/',views.homeworkDelete,name='homeworkDelete'),
    path('api/homeworkCheak/',views.homeworkCheak,name='homeworkCheak'),
    path('api/homeworkListGet/',views.homeworkGet,name='homeworkGet'),
    path('api/homeworkStudentGet/',views.homeworkListStudentGet,name='homeworkListStudentGet'),


    path('api/homework/studentByHomework/',views.homeworkStudentByHomeworkPage,name='homeworkStudentByHomeworkPage'),


    path('api/classSquare/list/',views.classSquareList,name='classSquareList'),
    path('api/classSquareGet/',views.classSquareGet,name='classSquareGet'),
    path('api/classSquareApply/',views.classSquareApply,name='classSquareApply'),


    path('api/myApplication/list/',views.myApplicationList,name='myApplicationList'),
    path('api/myApplicationListGet/',views.myApplicationListGet,name='myApplicationListGet'),


    path('api/classStudent/list/',views.classStudentList,name='classStudentList'),

    path('api/myclass/',views.myClass,name='myClass'),
    path('api/myClassGet/',views.myClassGet,name='myClassGet'),
    path('api/myClassStudentGet/',views.myClassStudentGet,name='myClassStudentGet'),


    path('api/myHomework/',views.myHomework,name='homework'),
    path('api/myHomeworkGet/',views.myHomeworkGet,name='myhomeworkGet'),
    path('api/myHomeworkDetail/',views.myHomeworkDetail,name='myhomeworkDetail'),
    path('api/myHomeworkSubmit/',views.myHomeworkSubmit,name='myhomeworkSubmit'),

    path('api/define/',views.define,name='define'),

    path('api/userdataAccess/',views.userdataAccess,name='userdataAccess'),
]