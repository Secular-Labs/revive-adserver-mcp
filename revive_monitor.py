#!/usr/bin/env python3
"""Revive Adserver monitoring for your own AI assistant. Free, from ReviveAdserverMod.

Runs on your computer over stdio. It talks only to your Revive server (XML-RPC API, read
methods only) and to the assistant that started it. Nothing is sent to us.
Needs Python 3.8+, no packages.

Environment: REVIVE_URL (e.g. https://ads.example.com/revive), REVIVE_USER,
REVIVE_PASSWORD, REVIVE_AGENCY_ID (default 1).
Use a dedicated user with the least access that can read your statistics.
"""
import datetime
import json
import os
import sys
import xmlrpc.client


def period(days, back=0):
    end = datetime.date.today() - datetime.timedelta(days=1 + back)
    start = end - datetime.timedelta(days=days - 1)
    at_midnight = lambda d: datetime.datetime(d.year, d.month, d.day)
    return at_midnight(start), at_midnight(end)


class Revive:
    def __init__(self):
        url = os.environ.get("REVIVE_URL", "").rstrip("/")
        if not url:
            raise RuntimeError("Set REVIVE_URL, REVIVE_USER and REVIVE_PASSWORD.")
        if not url.startswith("https://") and not url.startswith("http://localhost"):
            raise RuntimeError("REVIVE_URL must use https, so your password is not sent in clear text.")
        self.api = xmlrpc.client.ServerProxy(url + "/www/api/v2/xmlrpc/", use_builtin_types=True)
        self.agency = int(os.environ.get("REVIVE_AGENCY_ID", "1"))
        self.session = None

    def call(self, method, *args):
        if not self.session:
            self.session = self.api.ox.logon(os.environ.get("REVIVE_USER", ""), os.environ.get("REVIVE_PASSWORD", ""))
        return getattr(self.api.ox, method)(self.session, *args)

    def stats(self, kind, days, back=0):
        return self.call("agency%sStatistics" % kind, self.agency, *period(days, back))


def compare(now, before, key):
    """Flag drops and silent items between two equal periods."""
    old = {r.get(key + "ID", r.get(key + "Id")): r for r in before}
    flags, seen = [], set()
    for row in now:
        ident = row.get(key + "ID", row.get(key + "Id"))
        seen.add(ident)
        name = row.get(key + "Name", ident)
        imp, clicks = int(row.get("impressions") or 0), int(row.get("clicks") or 0)
        was = old.get(ident, {})
        was_imp, was_clicks = int(was.get("impressions") or 0), int(was.get("clicks") or 0)
        if was_imp >= 100 and imp < was_imp * 0.5:
            flags.append("%s: impressions fell from %d to %d" % (name, was_imp, imp))
        elif int(row.get("requests") or 0) >= 100 and imp == 0:
            flags.append("%s: has requests but no impressions" % name)
        elif was_imp >= 1000 and imp >= 1000 and was_clicks >= 10 and clicks / imp < was_clicks / was_imp * 0.5:
            flags.append("%s: click-through rate more than halved" % name)
    for ident, was in old.items():
        if ident not in seen and int(was.get("impressions") or 0) >= 100:
            flags.append("%s: delivered before, nothing now" % was.get(key + "Name", ident))
    return flags


def health_check(r, args):
    days = int(args.get("days") or 7)
    out = []
    for kind, key in (("Campaign", "campaign"), ("Publisher", "publisher")):
        now, before = r.stats(kind, days), r.stats(kind, days, days)
        total = lambda rows, f: sum(float(x.get(f) or 0) for x in rows)
        out.append("%ss: impressions %d (previous %d), clicks %d (previous %d), revenue %.2f (previous %.2f)" % (
            key.title(), total(now, "impressions"), total(before, "impressions"), total(now, "clicks"),
            total(before, "clicks"), total(now, "revenue"), total(before, "revenue")))
        flags = compare(now, before, key)
        out.extend("- " + f for f in flags[:20])
        if not flags:
            out.append("- nothing flagged")
    return "Last %d full days against the %d before.\n%s" % (days, days, "\n".join(out))


def ending_soon(r, args):
    horizon = datetime.date.today() + datetime.timedelta(days=int(args.get("days") or 14))
    out = []
    for adv in r.call("getAdvertiserListByAgencyId", r.agency):
        for c in r.call("getCampaignListByAdvertiserId", adv["advertiserId"]):
            end = c.get("endDate")
            if end and datetime.date.today() <= end.date() <= horizon:
                out.append("%s (%s) ends %s" % (c["campaignName"], adv["advertiserName"], end.date()))
    return "\n".join(out) or "No campaigns end in that period."


def rows_tool(kind):
    return lambda r, args: json.dumps(r.stats(kind, int(args.get("days") or 7))[:200], default=str)


TOOLS = {
    "health_check": ("Compare delivery with the previous period and flag problems", health_check),
    "campaigns_ending_soon": ("Campaigns ending within the next days (default 14)", ending_soon),
    "campaign_statistics": ("Requests, impressions, clicks and revenue by campaign", rows_tool("Campaign")),
    "zone_statistics": ("Delivery by zone", rows_tool("Zone")),
    "website_statistics": ("Delivery by website", rows_tool("Publisher")),
    "advertiser_statistics": ("Delivery by advertiser", rows_tool("Advertiser")),
    "banner_statistics": ("Delivery by banner", rows_tool("Banner")),
}


def handle(msg, revive):
    method, params = msg.get("method"), msg.get("params") or {}
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                "serverInfo": {"name": "revive-monitor", "version": "1.0.0"}}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [{"name": n, "description": d,
                           "inputSchema": {"type": "object", "properties": {"days": {"type": "integer", "minimum": 1, "maximum": 92}}},
                           "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": True}}
                          for n, (d, _) in TOOLS.items()]}
    if method == "tools/call":
        try:
            text = TOOLS[params["name"]][1](revive(), params.get("arguments") or {})
            return {"content": [{"type": "text", "text": text}]}
        except Exception as e:  # the assistant needs the reason, not a crash
            return {"content": [{"type": "text", "text": "Failed: %s" % str(e)[:300]}], "isError": True}
    raise KeyError(method)


def main():
    cache = []

    def revive():
        if not cache:
            cache.append(Revive())
        return cache[0]

    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if "id" not in msg:
            continue
        try:
            reply = {"result": handle(msg, revive)}
        except KeyError:
            reply = {"error": {"code": -32601, "message": "Method not found"}}
        print(json.dumps(dict(reply, jsonrpc="2.0", id=msg["id"])), flush=True)


if __name__ == "__main__":
    main()
