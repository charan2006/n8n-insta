#!/usr/bin/env python3
"""Manage Supabase triggers. The secret is in Vault, never in the cron command."""
import argparse
import json
import re
import subprocess
from urllib.parse import urlparse

import manage


def sql(statement, readonly=False):
    ref = urlparse(manage.config()["SUPABASE_URL"]).hostname.split(".")[0]
    result = subprocess.check_output(["npx", "--yes", "supabase@latest", "db", "query",
                                     "--remote=" + ref, "--read-only" if readonly else "--yes", statement])
    return json.loads(result)["rows"]


def request(host, endpoint):
    return f"""SELECT net.http_post(
      url := 'https://{host}/{endpoint}',
      headers := jsonb_build_object('Content-Type','application/json', 'Authorization',
        'Bearer ' || (SELECT decrypted_secret FROM vault.decrypted_secrets WHERE name='reel_factory_cron')),
      body := '{{}}'::jsonb, timeout_milliseconds := 30000) AS request_id"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("check", "enable", "evening", "burst", "chintu", "scripts", "disable", "status", "response"))
    parser.add_argument("--domain")
    parser.add_argument("--id", type=int)
    args = parser.parse_args()
    if args.action == "response":
        if not args.id:
            parser.error("Supply the check request ID")
        print(sql(f"select status_code,timed_out from net._http_response where id={args.id}", True))
        return
    if args.action in ("check", "enable", "evening", "burst", "chintu", "scripts"):
        if not re.fullmatch(r"[a-z0-9-]+\.up\.railway\.app", args.domain or ""):
            parser.error("Supply --domain with the service's Railway hostname")
        if args.action == "check":
            print(sql(request(args.domain, "check-cron")))
            return
        manage.idle()
        if args.action == "scripts":
            # Keep cron local to Postgres while idle. Only a due minute triggers HTTP.
            print(sql(f"""CREATE TABLE IF NOT EXISTS public.reel_factory_wakes (
                      slot bigint PRIMARY KEY CHECK (slot % 60 = 0));
                      ALTER TABLE public.reel_factory_wakes ENABLE ROW LEVEL SECURITY;
                      REVOKE ALL ON public.reel_factory_wakes FROM PUBLIC, anon, authenticated;
                      GRANT INSERT, SELECT ON public.reel_factory_wakes TO service_role;
                      NOTIFY pgrst, 'reload schema';
                      SELECT cron.schedule('reel-factory-scripts','* * * * *',$job$
                      DELETE FROM public.reel_factory_wakes WHERE slot < extract(epoch FROM now())-3600;
                      {request(args.domain,'script-release')}
                      WHERE EXISTS (SELECT 1 FROM public.reel_factory_wakes
                         WHERE extract(epoch FROM date_trunc('minute',now()))-slot IN (0,120,300,900))
                      $job$)"""))
        elif args.action == "chintu":
            # Only wake for the six scheduled days following the launch.
            from datetime import datetime, timedelta
            from zoneinfo import ZoneInfo
            first = datetime.now(ZoneInfo("Asia/Kolkata")).date()+timedelta(days=1)
            last = first+timedelta(days=5)
            print(sql(f"""SELECT cron.schedule('reel-factory-chintu','30,35,45 11 * * *',
                      $job${request(args.domain, 'chintu-release')}
                      WHERE (now() AT TIME ZONE 'Asia/Kolkata')::date BETWEEN '{first}' AND '{last}'$job$)"""))
        elif args.action == "evening":
            # 18:30/18:40 IST prepare, 19:00/19:10 IST publish only if approved.
            print(sql(f"""SELECT cron.schedule('reel-factory-evening','0,10,30,40 13 * * *',
                     $job${request(args.domain, 'evening')}$job$)"""))
        elif args.action == "burst":
            # Approved rapid slots run at 18:00, 18:30 ... 21:00 IST. Poll every five minutes.
            print(sql(f"""SELECT cron.schedule('reel-factory-burst','*/5 12-16 * * *',
                     $job${request(args.domain, 'burst-release')}$job$)"""))
    if args.action=="enable":
        # A second wake covers cold starts. The worker keys daily requests by IST date.
        print(sql(f"""SELECT cron.schedule('reel-factory-daily','30,40 2 * * *',
                 $job${request(args.domain, 'daily')}$job$);
                 SELECT cron.schedule('reel-factory-expire','15 * * * *',
                 $job${request(args.domain, 'expire')}$job$);
                 SELECT cron.schedule('reel-factory-burst','*/5 12-16 * * *',
                 $job${request(args.domain, 'burst-release')}$job$);"""))
    if args.action == "disable":
        print(sql("select cron.unschedule(jobid) from cron.job where jobname in ('reel-factory-daily','reel-factory-expire','reel-factory-evening','reel-factory-burst','reel-factory-chintu','reel-factory-scripts')"))
    print(sql("select jobname,schedule,active from cron.job where jobname like 'reel-factory-%'", True))


if __name__ == "__main__":
    main()
