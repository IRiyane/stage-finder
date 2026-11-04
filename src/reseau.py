import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

AGENT = "Mozilla/5.0 (compatible; StageFinder/2.0; projet personnel etudiant)"


def session(essais=3):
    s = requests.Session()
    s.headers.update({"User-Agent": AGENT, "Accept": "application/json, text/xml, */*"})
    regles = Retry(total=essais, backoff_factor=1.5, status_forcelist=[429, 500, 502, 503, 504],
                   allowed_methods=["GET", "POST"], respect_retry_after_header=False)
    adaptateur = HTTPAdapter(max_retries=regles, pool_maxsize=16)
    s.mount("https://", adaptateur)
    s.mount("http://", adaptateur)
    return s
