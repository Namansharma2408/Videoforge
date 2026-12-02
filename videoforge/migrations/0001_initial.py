# Generated as the initial VideoForge local-ledger migration.
import uuid
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="Project",
            fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
                    ("slug",models.SlugField(unique=True)),("name",models.CharField(max_length=200)),
                    ("created_at",models.DateTimeField(auto_now_add=True))],
        ),
        migrations.CreateModel(
            name="AssetPack",
            fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
                    ("slug",models.SlugField(unique=True)),("name",models.CharField(max_length=100)),
                    ("version",models.CharField(max_length=30)),("license_spdx",models.CharField(max_length=40)),
                    ("source_url",models.URLField()),("attribution_required",models.BooleanField(default=False)),
                    ("attribution_text",models.TextField(blank=True))],
        ),
        migrations.CreateModel(
            name="AudioClip",
            fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
                    ("cache_key",models.CharField(max_length=64,unique=True)),("text",models.TextField()),
                    ("voice",models.CharField(max_length=40)),("speed",models.FloatField()),
                    ("tts_engine",models.CharField(max_length=40)),("wav_path",models.CharField(max_length=500)),
                    ("sample_rate",models.PositiveIntegerField(default=48000)),
                    ("duration_samples",models.PositiveBigIntegerField()),("alignment",models.JSONField()),
                    ("alignment_score",models.FloatField()),("created_at",models.DateTimeField(auto_now_add=True)),
                    ("last_used_at",models.DateTimeField(auto_now=True))],
        ),
        migrations.CreateModel(
            name="VideoJob",
            fields=[("id",models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False,serialize=False)),
                    ("title",models.CharField(max_length=200)),("spec_sha256",models.CharField(db_index=True,max_length=64)),
                    ("spec_version",models.CharField(max_length=10)),("quality",models.CharField(max_length=10)),
                    ("width",models.PositiveIntegerField()),("height",models.PositiveIntegerField()),
                    ("fps",models.PositiveSmallIntegerField()),("total_frames",models.PositiveIntegerField(null=True)),
                    ("status",models.CharField(choices=[("queued","queued"),("validating","validating"),("audio","audio"),("aligning","aligning"),("compiling","compiling"),("rendering","rendering"),("assembling","assembling"),("qa","qa"),("done","done"),("failed_validation","failed_validation"),("failed_audio","failed_audio"),("failed_render","failed_render"),("failed_assemble","failed_assemble"),("failed_qa","failed_qa"),("cancelled","cancelled")],db_index=True,default="queued",max_length=20)),
                    ("engine_version",models.CharField(default="1.0.0",max_length=20)),("error_code",models.CharField(blank=True,max_length=12)),
                    ("error_message",models.TextField(blank=True)),("job_dir",models.CharField(max_length=500)),
                    ("created_at",models.DateTimeField(auto_now_add=True,db_index=True)),("started_at",models.DateTimeField(null=True)),
                    ("finished_at",models.DateTimeField(null=True)),
                    ("project",models.ForeignKey(null=True,on_delete=django.db.models.deletion.SET_NULL,to="videoforge.project"))],
        ),
        migrations.CreateModel(
            name="JobEvent",
            fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
                    ("ts",models.DateTimeField(auto_now_add=True)),("stage",models.CharField(max_length=20)),
                    ("level",models.CharField(max_length=8)),("code",models.CharField(blank=True,max_length=12)),
                    ("message",models.TextField()),("data",models.JSONField(default=dict)),
                    ("job",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name="events",to="videoforge.videojob"))],
        ),
        migrations.CreateModel(
            name="SceneRender",
            fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
                    ("scene_id",models.CharField(max_length=48)),("position",models.PositiveSmallIntegerField()),
                    ("start_frame",models.PositiveIntegerField()),("frames",models.PositiveIntegerField()),
                    ("cache_key",models.CharField(db_index=True,max_length=64)),("status",models.CharField(max_length=12)),
                    ("attempt",models.PositiveSmallIntegerField(default=0)),("intermediate_path",models.CharField(blank=True,max_length=500)),
                    ("render_seconds",models.FloatField(null=True)),("log_path",models.CharField(blank=True,max_length=500)),
                    ("job",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name="scenes",to="videoforge.videojob"))],
            options={"ordering":["position"],"constraints":[models.UniqueConstraint(fields=("job","scene_id"),name="uniq_job_scene")]},
        ),
        migrations.CreateModel(
            name="Artifact",
            fields=[("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
                    ("kind",models.CharField(max_length=12)),("path",models.CharField(max_length=500)),
                    ("size_bytes",models.PositiveBigIntegerField()),("sha256",models.CharField(max_length=64)),
                    ("job",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name="artifacts",to="videoforge.videojob"))],
        ),
        migrations.CreateModel(
            name="Asset",
            fields=[("asset_id",models.CharField(max_length=120,primary_key=True,serialize=False)),
                    ("kind",models.CharField(db_index=True,max_length=12)),("file_path",models.CharField(max_length=500)),
                    ("tags",models.JSONField(default=list)),("synonyms",models.JSONField(default=list)),
                    ("alt",models.CharField(blank=True,max_length=200)),("viewbox",models.CharField(blank=True,max_length=60)),
                    ("colorable",models.BooleanField(default=False)),("width",models.PositiveIntegerField(null=True)),
                    ("height",models.PositiveIntegerField(null=True)),("sha256",models.CharField(max_length=64)),
                    ("pack",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,to="videoforge.assetpack"))],
        ),
    ]
