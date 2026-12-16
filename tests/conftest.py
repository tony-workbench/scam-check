import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
# tests never touch the network: every RDAP / short-link answer comes from the recorded cache
os.environ["SCAM_CHECK_OFFLINE"] = "1"
os.environ["SCAM_CHECK_NET_CACHE"] = os.path.join(ROOT, "data", "net_cache.json")
