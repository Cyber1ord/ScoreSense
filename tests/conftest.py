"""The app works on the clock of the phone it runs on, so the tests pick one: UTC, whatever machine they run on. Tests about clocks set their own."""
import os
import time

os.environ["TZ"] = "UTC"
time.tzset()
