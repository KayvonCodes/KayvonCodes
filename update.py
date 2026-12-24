"""Adds new days from the GitHub contribution graph to commits.csv. Never lowers a day already recorded."""
import csv, json, os, urllib.request

LOGIN = "KayvonCodes"
q = '{user(login:"%s"){contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}' % LOGIN
req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": q}).encode(),
                             {"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"})
cal = json.load(urllib.request.urlopen(req))["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def merge(old, weeks):
    new = dict(old)
    start = min(old)
    for w in weeks:
        for d in w["contributionDays"]:
            if d["date"] >= start and d["contributionCount"] > new.get(d["date"], 0):
                new[d["date"]] = d["contributionCount"]
    return new


with open("commits.csv") as f:
    old = {r["date"]: int(r["commits"]) for r in csv.DictReader(f)}
new = merge(old, cal["weeks"])
if new != old:
    with open("commits.csv", "w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows([("date", "commits"), *sorted(new.items())])
print(sum(old.values()), "->", sum(new.values()))
