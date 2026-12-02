#!/usr/bin/env python3
import os
from django.core.management import execute_from_command_line
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "videoforge.settings")
execute_from_command_line()
