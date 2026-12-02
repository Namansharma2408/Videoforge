from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="upload-dashboard"),
    path("published/", views.published, name="published-videos"),
    path("add/", views.add, name="add-upload-video"),
    path("queue/<str:platform>/", views.queue_video, name="queue-upload-video"),
    path("cancel/<str:platform>/", views.cancel_video, name="cancel-upload-video"),
    path("sheet/", views.sheet, name="video-sheet"),
    path("sheet/save/", views.sheet_save, name="sheet-save"),
    path("sheet/thumbnail/", views.sheet_thumbnail, name="sheet-thumbnail"),
    path("sheet/image/", views.sheet_image, name="sheet-image"),
    path("sheet/bulk/", views.sheet_bulk, name="sheet-bulk"),
]
