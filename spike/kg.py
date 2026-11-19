"""Run the kaggle CLI with credentials from .env. Usage: python kg.py <kaggle args...>"""
import os, subprocess, sys
from env import load
env = load()
os.environ["KAGGLE_USERNAME"] = env["KAGGLE_USERNAME"]; os.environ["KAGGLE_API_TOKEN"] = env["KAGGLE_API_TOKEN"]
sys.exit(subprocess.run([sys.executable, "-m", "kaggle.cli", *sys.argv[1:]]).returncode)
