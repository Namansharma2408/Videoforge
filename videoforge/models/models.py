import uuid
from django.db import models
class Project(models.Model):
    slug=models.SlugField(unique=True); name=models.CharField(max_length=200); created_at=models.DateTimeField(auto_now_add=True)
class VideoJob(models.Model):
    class Status(models.TextChoices):
        QUEUED="queued"; VALIDATING="validating"; AUDIO="audio"; ALIGNING="aligning"; COMPILING="compiling"; RENDERING="rendering"; ASSEMBLING="assembling"; QA="qa"; DONE="done"; FAILED_VALIDATION="failed_validation"; FAILED_AUDIO="failed_audio"; FAILED_RENDER="failed_render"; FAILED_ASSEMBLE="failed_assemble"; FAILED_QA="failed_qa"; CANCELLED="cancelled"
    id=models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False); project=models.ForeignKey(Project,null=True,on_delete=models.SET_NULL); title=models.CharField(max_length=200); spec_sha256=models.CharField(max_length=64,db_index=True); spec_version=models.CharField(max_length=10); quality=models.CharField(max_length=10); width=models.PositiveIntegerField(); height=models.PositiveIntegerField(); fps=models.PositiveSmallIntegerField(); total_frames=models.PositiveIntegerField(null=True); status=models.CharField(max_length=20,choices=Status.choices,default="queued",db_index=True); engine_version=models.CharField(max_length=20,default="1.0.0"); error_code=models.CharField(max_length=12,blank=True); error_message=models.TextField(blank=True); job_dir=models.CharField(max_length=500); created_at=models.DateTimeField(auto_now_add=True,db_index=True); started_at=models.DateTimeField(null=True); finished_at=models.DateTimeField(null=True)
class JobEvent(models.Model):
    job=models.ForeignKey(VideoJob,on_delete=models.CASCADE,related_name="events"); ts=models.DateTimeField(auto_now_add=True); stage=models.CharField(max_length=20); level=models.CharField(max_length=8); code=models.CharField(max_length=12,blank=True); message=models.TextField(); data=models.JSONField(default=dict)
class SceneRender(models.Model):
    job=models.ForeignKey(VideoJob,on_delete=models.CASCADE,related_name="scenes"); scene_id=models.CharField(max_length=48); position=models.PositiveSmallIntegerField(); start_frame=models.PositiveIntegerField(); frames=models.PositiveIntegerField(); cache_key=models.CharField(max_length=64,db_index=True); status=models.CharField(max_length=12); attempt=models.PositiveSmallIntegerField(default=0); intermediate_path=models.CharField(max_length=500,blank=True); render_seconds=models.FloatField(null=True); log_path=models.CharField(max_length=500,blank=True)
    class Meta: constraints=[models.UniqueConstraint(fields=["job","scene_id"],name="uniq_job_scene")]; ordering=["position"]
class AudioClip(models.Model):
    cache_key=models.CharField(max_length=64,unique=True); text=models.TextField(); voice=models.CharField(max_length=40); speed=models.FloatField(); tts_engine=models.CharField(max_length=40); wav_path=models.CharField(max_length=500); sample_rate=models.PositiveIntegerField(default=48000); duration_samples=models.PositiveBigIntegerField(); alignment=models.JSONField(); alignment_score=models.FloatField(); created_at=models.DateTimeField(auto_now_add=True); last_used_at=models.DateTimeField(auto_now=True)
class Artifact(models.Model):
    job=models.ForeignKey(VideoJob,on_delete=models.CASCADE,related_name="artifacts"); kind=models.CharField(max_length=12); path=models.CharField(max_length=500); size_bytes=models.PositiveBigIntegerField(); sha256=models.CharField(max_length=64)
class AssetPack(models.Model):
    slug=models.SlugField(unique=True); name=models.CharField(max_length=100); version=models.CharField(max_length=30); license_spdx=models.CharField(max_length=40); source_url=models.URLField(); attribution_required=models.BooleanField(default=False); attribution_text=models.TextField(blank=True)
class Asset(models.Model):
    asset_id=models.CharField(max_length=120,primary_key=True); pack=models.ForeignKey(AssetPack,on_delete=models.CASCADE); kind=models.CharField(max_length=12,db_index=True); file_path=models.CharField(max_length=500); tags=models.JSONField(default=list); synonyms=models.JSONField(default=list); alt=models.CharField(max_length=200,blank=True); viewbox=models.CharField(max_length=60,blank=True); colorable=models.BooleanField(default=False); width=models.PositiveIntegerField(null=True); height=models.PositiveIntegerField(null=True); sha256=models.CharField(max_length=64)


class UploadJob(models.Model):
    class Platform(models.TextChoices):
        YOUTUBE = "youtube", "YouTube"
        INSTAGRAM = "instagram", "Instagram"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        UPLOADING = "uploading", "Uploading"
        FAILED = "failed", "Failed"
        UPLOADED = "uploaded", "Uploaded"

    platform = models.CharField(max_length=12, choices=Platform.choices)
    video = models.TextField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.QUEUED)
    attempts = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)
    remote_id = models.CharField(max_length=100, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["platform", "video"], name="unique_platform_video"),
        ]
        indexes = [models.Index(fields=["platform", "status", "id"])]


class MediaSync(models.Model):
    platform = models.CharField(max_length=12, choices=UploadJob.Platform.choices, primary_key=True)
    attempted_at = models.DateTimeField(null=True)
    verified_at = models.DateTimeField(null=True)
    updated_at = models.DateTimeField(auto_now=True)
    running = models.BooleanField(default=False)
    error = models.TextField(blank=True)


class PublishedVideo(models.Model):
    platform = models.CharField(max_length=12, choices=UploadJob.Platform.choices)
    remote_id = models.CharField(max_length=100)
    title = models.TextField()
    published_at = models.DateTimeField(null=True)
    permalink = models.URLField(max_length=500, blank=True)
    views = models.PositiveBigIntegerField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["platform", "remote_id"], name="unique_published_video"),
        ]
        indexes = [models.Index(fields=["platform", "-published_at"])]
