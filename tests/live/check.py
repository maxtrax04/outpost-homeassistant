"""Adds the integration in a real Home Assistant, as a person would. Run by run.sh, inside its container."""

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://localhost:8123"
FLOW = "/api/config/config_entries/flow"
TOKEN_FILE = "/tmp/outpost-check-token"
token = ""


def call(path, body=None, method=None, form=False):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    data = None
    if form:
        data = urllib.parse.urlencode(body).encode()
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(BASE + path, data, headers, method=method)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def wait_for(what, check, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            if check():
                print("ok  ", what)
                return
        except OSError, ValueError:
            pass
        time.sleep(2)
    sys.exit(f"FAIL {what}")


def expect(what, got, wanted):
    if got != wanted:
        sys.exit(f"FAIL {what}: {got!r}, expected {wanted!r}")
    print("ok  ", what)


def state(entity="weather.outpost"):
    return call(f"/api/states/{entity}")["state"]


def flow(url):
    started = call(FLOW, {"handler": "outpost"})
    return call(f"{FLOW}/{started['flow_id']}", {"url": url})


def entry_id():
    entries = call("/api/config/config_entries/entry")
    return next(entry["entry_id"] for entry in entries if entry["domain"] == "outpost")


def add():
    global token
    wait_for("Home Assistant started", lambda: call("/api/onboarding"), 240)
    code = call(
        "/api/onboarding/users",
        {
            "client_id": BASE,
            "name": "T",
            "username": "t",
            "password": "throwaway",
            "language": "en",
        },
    )["auth_code"]
    grant = {"grant_type": "authorization_code", "code": code, "client_id": BASE}
    token = call("/auth/token", grant, form=True)["access_token"]
    with open(TOKEN_FILE, "w") as file:
        file.write(token)
    print("     version", call("/api/config")["version"])

    expect(
        "a wrong address is refused", flow("nowhere.invalid")["errors"], {"base": "cannot_connect"}
    )
    expect("the server is added", flow("outpost.test/?theme=ink")["type"], "create_entry")
    wait_for("the weather shows", lambda: state() not in ("unknown", "unavailable"), 30)
    for name in ("temperature", "humidity", "pressure", "air_quality"):
        float(state(f"sensor.outpost_{name}"))
    expect("alerts are counted", state("sensor.outpost_alerts"), "3")
    expect("the severe alert is on", state("binary_sensor.outpost_severe_alert"), "on")
    expect("the data is not old", state("binary_sensor.outpost_data_problem"), "off")
    for kind, least in (("daily", 5), ("hourly", 20)):
        answer = call(
            "/api/services/weather/get_forecasts?return_response",
            {"entity_id": "weather.outpost", "type": kind},
        )
        count = len(answer["service_response"]["weather.outpost"]["forecast"])
        expect(f"the {kind} forecast is there ({count})", count >= least, True)


def manage():
    entry = entry_id()
    expect(
        "the same server is refused", flow("http://outpost.test")["reason"], "already_configured"
    )
    started = call(FLOW, {"handler": "outpost", "entry_id": entry})
    answer = call(f"{FLOW}/{started['flow_id']}", {"url": "http://outpost.test:80"})
    expect("the address can be changed", answer["reason"], "reconfigure_successful")
    data = call(f"/api/diagnostics/config_entry/{entry}")["data"]
    expect("diagnostics hide the place", data["weather"]["location"], "**REDACTED**")
    call(f"/api/config/config_entries/entry/{entry}", method="DELETE")
    left = [item["entity_id"] for item in call("/api/states") if "outpost" in item["entity_id"]]
    expect("removing it leaves nothing", left, [])


if __name__ == "__main__":
    step = sys.argv[1]
    if step != "add":
        with open(TOKEN_FILE) as file:
            token = file.read()
    if step == "add":
        add()
    elif step == "gone":
        wait_for("unavailable while Outpost is stopped", lambda: state() == "unavailable", 150)
    elif step == "back":
        gone = ("unknown", "unavailable")
        wait_for("back by itself", lambda: state() not in gone, 150)
    elif step == "manage":
        manage()
