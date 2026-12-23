"""Exercise the cloud approval boundary and recovery with no live service calls."""
import hashlib
import io
import json
from datetime import datetime, timedelta
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "cloud"))
import delivery
import server
import bulk
import ensemble


class ApprovalTest(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(server, "STATE", Path(folder)))
        self.enterContext(patch.object(server, "LIVE", True))
        self.enterContext(patch.dict(os.environ, TELEGRAM_CHAT_ID="123", TELEGRAM_BOT_TOKEN="test", IG_USER_ID="456",
                                     SUPABASE_URL="https://example.invalid", SUPABASE_SERVICE_KEY="test",
                                     SUPABASE_BUCKET="test"))
        self.enterContext(patch.object(delivery, "telegram"))
        self.enterContext(patch.object(delivery.time, "sleep"))
        self.http = self.enterContext(patch.object(delivery, "requests"))
        self.graph = self.enterContext(patch.object(delivery, "graph"))
        self.graph.side_effect = [{"id": "container"}, {"status_code": "FINISHED"},
                                  {"id": "media"}, {"permalink": "https://example.invalid/reel"}]
        server.recover()
        self.video = Path(folder) / "one.mp4"
        self.video.write_bytes(b"reviewed file")
        digest = hashlib.sha256(self.video.read_bytes()).hexdigest()
        with server.database() as db:
            db.execute("""INSERT INTO jobs(id, message, status, digest, caption, deadline)
                       VALUES ('one',77,'waiting',?,'Test',?)""", (digest, int(time.time()) + 90))

    def decide(self, action="approve", user=123, chat=123, message=77):
        server.decide({"from": {"id": user}, "message": {"chat": {"id": chat}, "message_id": message},
                       "data": action + ":one"})
        self.assertTrue(server.LOCK.acquire(timeout=5))
        server.LOCK.release()
        return server.lookup("one")["status"]

    def test_only_owner_and_original_message(self):
        for invalid in [{"user": 1}, {"chat": 2}, {"message": 3}, {"action": "other"}]:
            self.assertEqual(self.decide(**invalid), "waiting")
        self.http.post.assert_not_called()
        self.graph.assert_not_called()

    def test_rejection_final(self):
        self.assertEqual(self.decide("reject"), "rejected")
        self.assertEqual(self.decide(), "rejected")
        self.http.post.assert_not_called()
        self.assertFalse(self.video.exists())

    def test_expired(self):
        server.write("one", deadline=0)
        self.assertEqual(self.decide(), "expired")
        self.http.post.assert_not_called()

    def test_content_substitution(self):
        self.video.write_bytes(b"changed file")
        self.assertEqual(self.decide(), "failed")
        self.http.post.assert_not_called()

    def test_publish_once_and_cleanup(self):
        self.assertEqual(self.decide(), "posted")
        self.assertEqual(self.decide(), "posted")
        self.assertEqual(server.lookup("one")["media"], "media")
        self.assertEqual(self.graph.call_count, 4)
        self.http.delete.assert_called_once()

    def test_lost_publish_response(self):
        self.graph.side_effect = [{"id": "container"}, {"status_code": "FINISHED"}, TimeoutError()]
        self.assertEqual(self.decide(), "uncertain")
        server.recover()
        self.assertEqual(self.decide(), "uncertain")
        self.assertEqual(self.graph.call_count, 3)

    def test_restart_after_send(self):
        server.write("one", status="publishing", decision="approve")
        server.recover()
        self.assertEqual(self.decide(), "uncertain")
        self.graph.assert_not_called()

    def test_queued_daily_job_survives_restart_and_is_unique(self):
        key = "daily-2026-12-23"
        params = {"topic": "How does Wi-Fi work?"}
        self.assertEqual(server.enqueue(key, params)[0], 202)
        self.assertTrue(server.enqueue(key, params)[1]["duplicate"])
        server.recover()
        self.assertEqual(server.lookup(key)["status"], "queued")
        sent = threading.Event()

        def rendered(job):
            self.assertEqual(job["id"], key)
            server.write(key, stage="qc")

        def preview(job, path):
            sent.set()
            return {"message_id": 99, "date": int(time.time())}

        with patch.object(server, "render", rendered), patch.object(delivery, "preview", preview):
            server.write("one", deadline=0)
            server.dispatch()
            self.assertTrue(sent.wait(5))
            self.assertTrue(server.LOCK.acquire(timeout=5))
            server.LOCK.release()
            self.assertEqual(server.lookup(key)["status"], "waiting")
            self.assertEqual(server.lookup(key)["message"], 99)
        self.graph.assert_not_called()

    def test_series_calendar_across_month_and_year(self):
        first = datetime(2026,12,23,8,tzinfo=server.IST)
        self.assertEqual(server.daily(first-timedelta(minutes=1)), (200, {"early":True}))
        slots = []
        for i in range(12):
            day = first+timedelta(days=i)
            code, result = server.daily(day)
            self.assertEqual(code,202)
            self.assertTrue(server.daily(day+timedelta(minutes=10))[1]["duplicate"])
            row = server.lookup(result["id"])
            slots.append((row["series_no"],row["part"]))
            server.write(row["id"], status="rejected",message=i+100)
            if i == 3:
                server.recover()
        self.assertEqual(slots, [(i//5,i%5+1) for i in range(12)])
        self.assertEqual(len({server.episodes.concept(i)[1] for i in range(12)}),12)
        self.assertTrue(all(server.episodes.concept(i)[1]!=server.episodes.concept(i+1)[1] for i in range(25)))

    def test_failed_render_and_manual_request_do_not_advance_episode(self):
        now = datetime(2026,12,23,8,tzinfo=server.IST)
        _, result = server.daily(now)
        server.write(result["id"], status="failed")
        server.enqueue("manual-77",{"topic":"Extra request"})
        self.assertEqual(server.series_slot()["part"],1)
        _, retry = server.daily(now+timedelta(days=1))
        self.assertEqual(server.lookup(retry["id"])["part"],1)

    def test_failed_earlier_day_does_not_leave_a_gap_in_the_queue(self):
        now = datetime(2026,12,23,8,tzinfo=server.IST)
        _, first = server.daily(now)
        _, second = server.daily(now+timedelta(days=1))
        server.write(first["id"],status="failed")
        server.write("one",status="rejected")
        with patch.object(server,"render") as render, patch.object(delivery,"preview") as preview:
            preview.return_value = {"message_id":100,"date":int(time.time())}
            server.dispatch()
            self.assertTrue(server.LOCK.acquire(timeout=5))
            server.LOCK.release()
            self.assertEqual(render.call_args.args[0]["part"],1)
            self.assertEqual(server.lookup(second["id"])["status"],"waiting")
        self.graph.assert_not_called()

    def offer(self):
        day = (datetime.now(server.IST)+timedelta(days=1)).replace(hour=8,minute=0,second=0)
        data = dict(part=1,day=day.date().isoformat(),message=14,seconds=19.5,
                    digest=hashlib.sha256(self.video.read_bytes()).hexdigest())
        original = dict(message_id=14,chat={"id":123},video=dict(width=1080,height=1920,file_size=13,file_id="test"))
        def telegram(method,**params):
            if method=="sendMessage":
                return dict(message_id=25,reply_to_message=original)
            if method=="getFile":
                return {"file_path":"test"}
            if method=="editMessageReplyMarkup":
                return {"reply_markup":json.loads(params["reply_markup"])}
        self.http.get.return_value.__enter__.return_value.iter_content.return_value = [self.video.read_bytes()]
        with patch.dict(os.environ,TELEGRAM_BOT_TOKEN="test"),patch.object(delivery,"telegram",telegram),server.database() as db:
            self.assertEqual(server.advance.offer(db,server.STATE,data)[0],201)
            self.assertEqual(server.advance.offer(db,server.STATE,data)[0],200)
        return day

    def early(self, day,action="book",message=25,user=123):
        return server.decide({"from":{"id":user},"message":{"chat":{"id":123},"message_id":message},
                              "data":action+":"+day.date().isoformat()})

    def test_schedule_then_release_only_once_on_correct_day(self):
        day = self.offer()
        self.assertEqual(self.early(day,user=111),"Unauthorized")
        self.assertIn("no longer",self.early(day,message=44))
        self.assertIn("scheduled",self.early(day))
        self.assertIn("no longer",self.early(day,"skip"))
        server.recover()
        self.assertEqual(server.series_slot()["part"],1)
        self.assertEqual(server.daily(day-timedelta(minutes=1))[1],{"early":True})
        self.graph.assert_not_called()
        server.write("one",status="rejected")
        with patch.object(server,"datetime") as clock,patch.object(server,"render") as render:
            clock.now.return_value=day
            _,result=server.daily(day)
            self.assertTrue(server.LOCK.acquire(timeout=5))
            server.LOCK.release()
            self.assertTrue(server.daily(day+timedelta(minutes=10))[1]["duplicate"])
            render.assert_not_called()
        self.assertEqual(server.lookup(result["id"])["status"],"posted")
        self.assertEqual(self.graph.call_count,4)
        self.assertEqual(server.series_slot()["part"],2)

    def test_advance_rejection_skips_exactly_one_slot(self):
        day=self.offer()
        self.assertIn("rejected",self.early(day,"skip"))
        self.assertIn("no longer",self.early(day))
        _,result=server.daily(day)
        self.assertEqual(server.lookup(result["id"])["status"],"rejected")
        self.assertEqual(server.series_slot()["part"],2)
        self.graph.assert_not_called()

    def test_move_approved_video_today_consumes_tomorrow_only_once(self):
        day=self.offer()
        now=day-timedelta(days=1)
        data=dict(day=day.date().isoformat(),message=25,digest=server.lookup("one")["digest"])
        server.write("one",status="rejected")
        self.assertEqual(server.move_to_today(data,now)[0],409)
        self.assertIn("scheduled",self.early(day))
        self.assertEqual(server.move_to_today(dict(data,message=26),now)[0],409)
        with patch.object(server,"datetime") as clock, patch.object(server,"render") as render:
            clock.now.return_value=now
            code,result=server.move_to_today(data,now)
            self.assertEqual(code,202)
            self.assertTrue(server.LOCK.acquire(timeout=5))
            server.LOCK.release()
            self.assertEqual(server.lookup(result["id"])["status"],"posted")
            self.assertEqual(server.move_to_today(data,now)[0],409)
            self.assertTrue(server.daily(now)[1]["duplicate"])
            self.assertTrue(server.daily(day)[1]["already_moved"])
            self.assertTrue(server.daily(day+timedelta(minutes=10))[1]["already_moved"])
            render.assert_not_called()
        self.assertEqual(self.graph.call_count,4)
        self.assertEqual(server.series_slot()["part"],2)

    def test_lapsed_advance_offer_requires_new_review(self):
        day=self.offer()
        with server.database() as db:
            db.execute("UPDATE advance SET deadline=0")
        self.assertIn("no longer",self.early(day))
        server.expire()
        self.assertFalse(server.advance.media(server.STATE,day.date().isoformat()).exists())
        _,result=server.daily(day)
        job=server.lookup(result["id"])
        self.assertEqual(job["status"],"queued")
        self.assertIsNone(job["decision"])
        self.assertIsNone(job["message"])
        self.graph.assert_not_called()

    def test_close_gap_preserves_approvals_media_and_open_buttons(self):
        first=self.offer()
        today=first-timedelta(days=1)
        self.early(first)
        with server.database() as db:
            db.execute("UPDATE advance SET claimed=1 WHERE part=1")
            db.execute("""INSERT INTO jobs(id,part,series_no,message,status,media)
                          VALUES(?,1,0,25,'posted','confirmed')""",("daily-"+today.date().isoformat(),))
            for part in range(2,6):
                day=(today+timedelta(days=part)).date().isoformat()
                video=server.advance.media(server.STATE,day)
                video.write_bytes(f"part {part}".encode())
                db.execute("""INSERT INTO advance(day,run_day,part,message,deadline,status,digest)
                              VALUES(?,?,?,?,unixepoch()+3600,?,?)""",
                           (day,day,part,24+part,"scheduled" if part<5 else "open",
                            hashlib.sha256(video.read_bytes()).hexdigest()))
        for _ in range(2):
            with server.database() as db:
                code,res=server.advance.close_gap(db,server.STATE,today.date(),"confirmed")
                self.assertEqual(code,200)
                self.assertEqual([r["status"] for r in res["calendar"]],["scheduled"]*3+["open"])
        server.recover()
        new_day=(today+timedelta(days=4)).date().isoformat()
        self.assertIn(server.advance.label(new_day),self.early(today+timedelta(days=5),message=29))
        for part in range(2,6):
            run=today+timedelta(days=part-1)
            code,result=server.daily(run)
            self.assertEqual(code,202)
            job=server.lookup(result["id"])
            self.assertEqual((job["part"],job["status"],job["message"]),(part,"ready",24+part))
            self.assertEqual((server.STATE/(job["id"]+".mp4")).read_bytes(),f"part {part}".encode())
            self.assertTrue(server.daily(run+timedelta(minutes=10))[1]["duplicate"])
        _,result=server.daily(today+timedelta(days=5))
        self.assertEqual(server.lookup(result["id"])["topic"],"AI Kitchen · Part 1/5")
        self.graph.assert_not_called()

    def evening_offer(self, day, part=1):
        key="early-"+day.date().isoformat()
        video=server.STATE/(key+".mp4")
        video.write_bytes(b"evening master")
        digest=hashlib.sha256(video.read_bytes()).hexdigest()
        with server.database() as db:
            db.execute("""INSERT INTO jobs(id,series_no,part,status,deadline,message,digest,caption)
                VALUES(?,-1,?,'offered',?,99,?,'Test')""",(key,part,int(day.timestamp())+5400,digest))
        return key

    def test_independent_evening_release_after_restart(self):
        day=datetime(2026,12,22,13,30,tzinfo=server.IST)
        key=self.evening_offer(day)
        noon=day.replace(hour=12)
        self.assertEqual(server.evening(noon)[1],{"early":True})
        self.assertIn("no longer",server.decide_evening(key,"approve",123,day))
        self.assertIn("scheduled",server.decide_evening(key,"approve",99,day))
        server.recover()
        self.assertEqual(server.lookup(key)["status"],"scheduled")
        self.assertEqual(server.series_slot()["part"],1)
        self.assertEqual(server.evening_slot(day)["part"],2)
        self.assertTrue(server.evening(day.replace(hour=18))[1]["duplicate"])
        self.graph.assert_not_called()
        due=day.replace(hour=19,minute=0)
        with patch.object(server,"datetime") as clock:
            clock.now.return_value=due
            self.assertTrue(server.LOCK.acquire(timeout=5))  # First release wake loses a race.
            self.assertEqual(server.evening(due)[0],202)
            self.assertEqual(server.lookup(key)["status"],"ready")
            server.LOCK.release()
            self.assertEqual(server.evening(due+timedelta(minutes=10))[0],202)
            self.assertTrue(server.LOCK.acquire(timeout=5))
            server.LOCK.release()
            self.assertTrue(server.evening(due+timedelta(minutes=20))[1]["duplicate"])
        self.assertEqual(server.lookup(key)["status"],"posted")
        self.assertEqual(server.lookup("one")["status"],"waiting")
        self.assertEqual(self.graph.call_count,4)

    def test_future_approval_cannot_post_now_and_rejection_is_final(self):
        day=datetime(2026,12,22,13,30,tzinfo=server.IST)
        tomorrow=day+timedelta(days=1)
        key=self.evening_offer(tomorrow,2)
        self.assertIn("Invalid",server.decide_evening(key,"now",99,day))
        self.assertIn("rejected",server.decide_evening(key,"reject",99,day))
        self.assertIn("no longer",server.decide_evening(key,"approve",99,day))
        self.assertTrue(server.evening(tomorrow.replace(hour=19))[1]["duplicate"])
        self.assertEqual(server.evening_slot(day)["part"],1)
        self.graph.assert_not_called()

    def test_evening_launch_upload_and_expired_fresh_review(self):
        day=datetime.now(server.IST).replace(hour=13,minute=0)
        data=self.video.read_bytes()
        digest=hashlib.sha256(data).hexdigest()
        with patch.object(server,"datetime") as clock,patch.object(server,"inspect_video") as qc,patch.object(delivery,"preview") as send:
            clock.now.return_value=day
            send.return_value=dict(message_id=88,date=int(day.timestamp()),reply_markup=True)
            qc.return_value=dict(digest=digest,bytes=len(data),seconds=18,caption="test")
            for expected in (201,200):
                code,result=server.evening_preview(1,day.date().isoformat(),digest,io.BytesIO(data),len(data))
                self.assertEqual(code,expected)
            send.assert_called_once()
        key=result["id"]
        late=day.replace(hour=18,minute=30)
        self.assertIn("no longer",server.decide_evening(key,"approve",88,late))
        _,fresh=server.evening(late)
        self.assertNotEqual(fresh["id"],key)
        self.assertEqual(server.lookup(fresh["id"])["series_no"],-1)
        self.assertIsNone(server.lookup(fresh["id"])["decision"])
        self.graph.assert_not_called()

    def test_evening_calendar_independent_after_two_cycles(self):
        day=datetime(2026,12,22,18,30,tzinfo=server.IST)
        for i in range(12):
            when=day+timedelta(days=i)
            code,result=server.evening(when)
            self.assertEqual(code,202)
            self.assertTrue(server.evening(when+timedelta(minutes=10))[1]["duplicate"])
            row=server.lookup(result["id"])
            self.assertEqual((row["series_no"],row["part"]),(-1-i//5,i%5+1))
            server.write(result["id"],status="rejected",message=100+i)
        self.assertEqual(server.series_slot()["part"],1)
        self.graph.assert_not_called()

    def burst_preview(self, part, day, text=b"burst master"):
        self.enterContext(patch.object(server.time, "time", return_value=day.timestamp()))
        fake = type("Clock", (datetime,), {"now": classmethod(lambda cls, tz=None: day.replace(tzinfo=None) if tz is None else day.astimezone(tz))})
        digest = hashlib.sha256(text).hexdigest()
        message = 300 + part
        def inspect(path, caption, series):
            return dict(digest=hashlib.sha256(path.read_bytes()).hexdigest(), seconds=20.0,
                        bytes=path.stat().st_size, caption=caption)
        sent = dict(message_id=message, date=int(day.timestamp()), reply_markup=object())
        with patch.object(server, "datetime", fake), patch.object(server, "inspect_video", inspect), \
             patch.object(delivery, "preview", return_value=sent) as send:
            code, result = server.burst_preview(part, day.date().isoformat(), digest, io.BytesIO(text), len(text))
            if code == 201:
                self.assertEqual(send.call_count, 1)
                preview_job = send.call_args.args[0]
                self.assertEqual((preview_job["part"], preview_job["total"], preview_job["title"]),
                                 (part, 7, server.burst.BURST[part - 1]["title"]))
        self.assertEqual(code, 201)
        self.assertEqual(result["message"], message)
        return result["id"], message

    def test_burst_approval_release_and_parallel_evening(self):
        day = datetime(2026, 12, 22, 17, 0, tzinfo=server.IST)
        key, message = self.burst_preview(1, day)
        # The regular 18:30 evening preview still prepares independently.
        self.assertEqual(server.evening(day.replace(hour=18, minute=30))[0], 202)
        self.assertEqual(server.lookup("evening-2026-12-22")["series_no"], -1)
        self.assertIn("6:00 PM", server.decide_burst(key, "approve", message, day))
        self.assertIn("no longer", server.decide_burst(key, "approve", message, day))
        self.assertEqual(server.lookup(key)["status"], "scheduled")
        due = day.replace(hour=18, minute=0)
        with patch.object(server.time, "time", return_value=due.timestamp()):
            self.assertEqual(server.burst_release(due.replace(hour=17, minute=55))[0], 200)
            self.assertEqual(server.burst_release(due)[0], 202)
            self.assertTrue(server.LOCK.acquire(timeout=5))
            server.LOCK.release()
            self.assertEqual(server.burst_release(due + timedelta(minutes=10))[0], 200)
            self.assertEqual(server.lookup(key)["status"], "posted")
        self.assertEqual(self.graph.call_count, 4)
        self.assertFalse((server.STATE / (key + ".mp4")).exists())

    def test_burst_batch_approval_independent_slots_and_rejection(self):
        day = datetime(2026, 12, 22, 17, 0, tzinfo=server.IST)
        p1, m1 = self.burst_preview(1, day)
        p2, m2 = self.burst_preview(2, day)
        self.assertIn("rejected", server.decide_burst(p1, "reject", m1, day))
        self.assertIn("Burst approved: 1 parts", server.burst_all(day.date().isoformat(), "approve", day))
        self.assertIn("No Burst", server.burst_all(day.date().isoformat(), "approve", day))
        self.assertEqual((server.lookup(p1)["status"], server.lookup(p2)["status"]), ("rejected", "scheduled"))
        early = day.replace(hour=18, minute=0)
        with patch.object(server.time, "time", return_value=early.timestamp()):
            self.assertEqual(server.burst_release(early)[0], 200)
        due = day.replace(hour=18, minute=30)
        with patch.object(server.time, "time", return_value=due.timestamp()):
            self.assertEqual(server.burst_release(due)[0], 202)
            self.assertTrue(server.LOCK.acquire(timeout=5))
            server.LOCK.release()
        self.assertEqual(server.lookup(p2)["status"], "posted")
        self.assertEqual(self.graph.call_count, 4)
        p3, m3 = self.burst_preview(3, day)
        self.assertEqual(server.lookup(p3)["deadline"], int(day.replace(hour=19, minute=0).timestamp()))
        with patch.object(server.time, "time", return_value=day.replace(hour=18, minute=45).timestamp()):
            server.expire()
        self.assertEqual(server.lookup(p3)["status"], "offered")
        with patch.object(server.time, "time", return_value=day.replace(hour=19, minute=45).timestamp()):
            server.expire()
            self.assertIn("no longer", server.decide_burst(p3, "approve", m3, day.replace(hour=19, minute=45)))
            self.assertEqual(server.burst_release(day.replace(hour=19, minute=30))[0], 200)
        self.assertEqual(server.lookup(p3)["status"], "expired")
        self.assertFalse((server.STATE / (p3 + ".mp4")).exists())
        self.assertEqual(self.graph.call_count, 4)

    def test_burst_preview_window_and_icc_review_card(self):
        day = datetime(2026, 12, 22, 17, 0, tzinfo=server.IST)
        data = b"burst master"
        digest = hashlib.sha256(data).hexdigest()
        for moment in (day.replace(hour=18, minute=0), day + timedelta(days=1)):
            fake = type("Clock", (datetime,), {"now": classmethod(lambda cls, tz=None, m=moment: m.replace(tzinfo=None) if tz is None else m.astimezone(tz))})
            with patch.object(server, "datetime", fake):
                self.assertEqual(server.burst_preview(1, day.date().isoformat(), digest, io.BytesIO(data), len(data)), (400, {}))
        env = patch.dict(os.environ, TELEGRAM_CHAT_ID="123", TELEGRAM_BOT_TOKEN="test")
        job = dict(id="burst-2026-12-22-p4", caption="Creator Circle caption", seconds=20.0, part=4, total=7,
                   title="Collab, not compete", burst_at=int(day.replace(hour=19, minute=30).timestamp()),
                   deadline=int(day.replace(hour=19, minute=30).timestamp()), digest=digest)
        video = server.STATE / "card.mp4"
        video.write_bytes(data)
        with env, patch.object(delivery, "telegram") as tg:
            delivery.preview(job, video)
        args, kwargs = tg.call_args
        self.assertEqual(args[0], "sendVideo")
        self.assertIn("PART 4/7 · 7:30 PM IST", kwargs["caption"])
        self.assertIn("Review by 7:30 PM IST", kwargs["caption"])
        keyboard = json.loads(kwargs["reply_markup"])["inline_keyboard"]
        self.assertEqual(keyboard[0][0]["callback_data"], "approve:burst-2026-12-22-p4")
        self.assertEqual(keyboard[1][0]["callback_data"], "burstall:2026-12-22")

    def test_burst_retime_moves_pending_slots_and_refreshes_cards(self):
        day = datetime(2026, 12, 22, 17, 0, tzinfo=server.IST)
        key, message = self.burst_preview(4, day)
        with server.database() as db:
            db.execute("UPDATE jobs SET scheduled_at=?,deadline=? WHERE id=?",
                       (int(day.replace(hour=21).timestamp()), int(day.replace(hour=20, minute=55).timestamp()), key))
        env = patch.dict(os.environ, TELEGRAM_CHAT_ID="123")
        with env, patch.object(delivery, "telegram") as tg:
            code, result = server.burst_retime(day.date().isoformat(), day)
        self.assertEqual(code, 200)
        self.assertEqual(result["first"], "6:00 PM")
        self.assertEqual(result["updated"], [key])
        row = server.lookup(key)
        self.assertEqual(row["scheduled_at"], int(day.replace(hour=19, minute=30).timestamp()))
        self.assertEqual(row["deadline"], row["scheduled_at"])
        self.assertEqual(tg.call_args.args[0], "editMessageCaption")
        self.assertEqual(tg.call_args.kwargs["message_id"], message)
        self.assertIn("PART 4/7 · 7:30 PM IST", tg.call_args.kwargs["caption"])
        buttons = json.loads(tg.call_args.kwargs["reply_markup"])["inline_keyboard"]
        self.assertEqual(buttons[0][0]["callback_data"], "approve:" + key)
        self.assertEqual(server.burst_retime((day + timedelta(days=1)).date().isoformat(), day), (400, {}))

    def comedy_offer(self, part):
        data = b"checked video"
        digest = hashlib.sha256(data).hexdigest()
        today = datetime.now(server.IST).date().isoformat()
        delivery.telegram.return_value = {"message_id":400+part,"reply_markup":True}
        with patch.object(server,"inspect_video",return_value=dict(digest=digest,seconds=24.3,bytes=len(data))):
            code,result = server.chintu_preview(part,today,digest,io.BytesIO(data),len(data))
        self.assertEqual(code,201)
        args = delivery.telegram.call_args.kwargs
        buttons = json.loads(args["reply_markup"])["inline_keyboard"]
        self.assertEqual(len(buttons),1)
        self.assertEqual(buttons[0][0]["callback_data"],"approve:"+result["id"])
        self.assertIn("Post now" if part==1 else "5 PM IST", args["caption"])
        return result["id"]

    def comedy_decide(self, part, action="approve", user=123, message=None):
        return server.decide({"from":{"id":user}, "message":{"chat":{"id":123},
                              "message_id":message or 400+part}, "data":f"{action}:chintu-s1-p{part}"})

    def test_comedy_immediate_requires_owner_and_matching_card(self):
        first = self.comedy_offer(1)
        self.assertEqual(self.comedy_decide(1,user=555),"Unauthorized")
        self.assertIn("no longer",self.comedy_decide(1,message=402))
        self.assertEqual(server.lookup(first)["status"],"offered")
        self.graph.assert_not_called()
        self.assertIn("immediate",self.comedy_decide(1))
        self.assertTrue(server.LOCK.acquire(timeout=5))
        server.LOCK.release()
        self.assertEqual(server.lookup(first)["status"],"posted")
        self.assertIn("no longer",self.comedy_decide(1))
        self.assertEqual(self.graph.call_count,4)
        self.assertEqual(server.lookup("one")["status"],"waiting")

    def test_new_launch_card_needs_new_approval_and_same_file(self):
        first = self.comedy_offer(1)
        second = self.comedy_offer(2)
        self.comedy_decide(2)
        slot = server.lookup(second)["scheduled_at"]
        data = b"checked video"
        digest = server.lookup(first)["digest"]
        day = datetime.fromtimestamp(server.lookup(first)["created"],server.IST).date().isoformat()
        def retry(checksum=digest):
            return server.chintu_preview(1,day,checksum,io.BytesIO(data),len(data),renew=True)
        self.assertEqual(retry()[0],409)
        server.write(first,deadline=0)
        self.assertEqual(retry("changed")[0],409)
        delivery.telegram.return_value = dict(message_id=501,reply_markup=True)
        with patch.object(server,"inspect_video",return_value=dict(digest=digest,seconds=24.5,bytes=len(data))):
            code, result = retry()
            self.assertEqual(code,201)
            self.assertTrue(retry()[1]["duplicate"])
        self.assertEqual(server.lookup(first)["status"],"expired")
        self.assertIn("no longer",self.comedy_decide(1))
        key = result["id"]
        self.assertIn("no longer",server.decide_timed(key,"approve",401))
        self.graph.assert_not_called()
        self.assertIn("immediate",server.decide_timed(key,"approve",501))
        self.assertTrue(server.LOCK.acquire(timeout=5))
        server.LOCK.release()
        self.assertEqual(server.lookup(key)["status"],"posted")
        self.assertEqual(server.lookup(second)["status"],"scheduled")
        self.assertEqual(server.lookup(second)["scheduled_at"],slot)
        self.assertEqual(self.graph.call_count,4)

    def test_comedy_calendar_approval_restart_and_cold_start(self):
        today = datetime.now(server.IST)
        self.comedy_offer(1)
        for part in range(2,8):
            key = self.comedy_offer(part)
            when = (today+timedelta(days=part-1)).replace(hour=17,minute=0,second=0,microsecond=0)
            self.assertEqual(server.lookup(key)["scheduled_at"],int(when.timestamp()))
        self.assertEqual(server.series_slot()["part"],1)
        self.assertEqual(server.evening_slot()["part"],1)
        self.assertIn("scheduled",self.comedy_decide(2))
        server.recover()
        due = server.lookup("chintu-s1-p2")["scheduled_at"]
        with patch.object(server.time,"time",return_value=due-1):
            self.assertEqual(server.chintu_release()[0],200)
            self.assertIn("no longer",self.comedy_decide(1))
            self.graph.assert_not_called()
        with patch.object(server.time,"time",return_value=due+300):
            self.assertEqual(server.chintu_release()[0],202)
            self.assertTrue(server.LOCK.acquire(timeout=5))
            server.LOCK.release()
            self.assertEqual(server.chintu_release()[0],200)
            self.assertEqual(server.lookup("chintu-s1-p2")["status"],"posted")
        self.assertEqual(self.graph.call_count,4)

    def test_comedy_skip_rejection_expiry_and_stale_release(self):
        first, second, third = [self.comedy_offer(i) for i in range(1,4)]
        self.assertIn("rejected",self.comedy_decide(1,"reject"))
        self.assertIn("no longer",self.comedy_decide(1))
        self.assertIn("scheduled",self.comedy_decide(3))
        with patch.object(server.time,"time",return_value=server.lookup(second)["deadline"]):
            self.assertIn("no longer",self.comedy_decide(2))
            server.chintu_release()
            self.assertEqual(server.lookup(second)["status"],"expired")
        with patch.object(server.time,"time",return_value=server.lookup(third)["deadline"]+3600):
            server.chintu_release()
            self.assertEqual(server.lookup(third)["status"],"expired")
        for key in (first,second,third):
            self.assertFalse((server.STATE/(key+".mp4")).exists())
        self.graph.assert_not_called()

    def test_draft_private_deduplicated_no_render_or_booking(self):
        import ig_agent
        draft = ig_agent.check(dict(title="The Deadline",hooks=[
            [14,"bot","Still blank after 12 pages?","Exam tomorrow?"],
            [2,"bot","Stop rereading your 12 pages of notes.","Close the book","बारह पन्ने मत पढ़ो।"],
            [24,"bot","Your 12 pages of notes just failed you.","12 pages left"]],
            body=[["chintu","My exam's tomorrow, Bot!","Tomorrow!"],["bot","What's a stack?","Stack?"],
                  ["chintu","This?","A pile? "],["bot","Put the red plate on top of these 2 plates.","Red on top"],
                  ["bot","Which comes off first?","Which one?"],["chintu","Red! Last in, first out!","LIFO"],
                  ["bot","You just explained a stack without even opening your notes once, Chintu.","Stack = LIFO"],
                  ["chintu","Only 12 pages left.","Save it"]]))
        self.assertTrue(draft["lines"][0][1].startswith("Stop"))
        self.assertIn("Bot: बारह पन्ने मत पढ़ो। | Stop",draft["command"])
        self.assertIn("without even opening your notes once",draft["command"])
        self.assertTrue(all(b["dur"]<=4 for b in draft["timing"]["beats"]))
        message = {"chat":{"id":123},"from":{"id":321},"text":"/draft A test"}
        with patch.object(server.subprocess,"check_output",return_value=json.dumps(
                dict(report=ig_agent.report(draft),command=draft["command"]))) as llm, \
                patch.object(server,"render") as render, patch.object(delivery,"reserve_wake") as wake:
            server.webhook(dict(message=message,update_id=99))
            self.assertFalse(server.lookup("draft-99"))
            message["from"]["id"]=123
            for _ in range(2):
                server.webhook(dict(message=message,update_id=99))
            self.assertTrue(server.LOCK.acquire(timeout=5))
            server.LOCK.release()
            self.assertEqual(server.lookup("draft-99")["status"],"drafted")
            llm.assert_called_once()
            self.assertNotIn("TELEGRAM_CHAT_ID",llm.call_args.kwargs["env"])
            render.assert_not_called()
            wake.assert_not_called()
            self.graph.assert_not_called()

    def test_master_review_and_calendar_do_not_grant_approval(self):
        data = b"private master"
        digest = hashlib.sha256(data).hexdigest()
        meta = dict(when="tomorrow 17:00",title="The Stack Test",caption="Save this. #CS")
        def offer():
            return server.script_preview(meta,digest,io.BytesIO(data),len(data))
        with patch.object(server,"inspect_video",return_value=dict(digest=digest,seconds=24.8,
                          caption=meta["caption"],bytes=len(data))), patch.object(delivery,"reserve_wake") as wake:
            delivery.telegram.return_value = dict(message_id=555)
            code,review = offer()
            self.assertEqual(code,201)
            self.assertTrue(offer()[1]["duplicate"])
            wake.assert_called_once_with(review["scheduled_at"])
        rows = server.week()
        offered=[r for r in rows if r["when"]==review["scheduled_at"]]
        self.assertEqual(len(offered),1)
        self.assertEqual(offered[0]["status"],"review")
        self.assertIn("The Stack Test",offered[0]["title"])
        self.assertEqual(sum("AI Kitchen 1/5" in r["title"] for r in rows),1)
        self.assertEqual(sum("Room Remix 1/5" in r["title"] for r in rows),1)
        self.assertIsNone(server.lookup(review["id"])["decision"])
        self.assertIn("rejected",server.decide_timed(review["id"],"reject",555))
        self.assertIn("no longer",server.decide_timed(review["id"],"approve",555))
        with patch.object(server.time,"time",return_value=review["scheduled_at"]):
            self.assertEqual(server.timed_release("script-%")[0],200)
        self.graph.assert_not_called()

    def test_withdraw_pending_demo_requires_matching_card(self):
        key = "script-master-"+"a"*32
        with patch.object(server,"dispatch"):
            server.enqueue(key,dict(topic="Reference only"))
        server.write(key,status="offered",message=69,deadline=int(time.time())+600)
        self.assertEqual(server.withdraw_master(key,70)[0],409)
        self.assertEqual(server.withdraw_master(key,69)[0],200)
        self.assertIn("no longer",server.decide_timed(key,"approve",69))
        self.assertEqual(server.lookup(key)["status"],"withdrawn")
        self.graph.assert_not_called()

    def test_story_rotation_and_telegram_edit(self):
        import stories
        with patch.object(server,"dispatch"):
            for n in range(7):
                server.enqueue(f"manual-{n}",{"topic":"A birthday"})
            jobs=[server.lookup(f"manual-{n}") for n in range(7)]
            self.assertEqual({job["edit"] for job in jobs},set(stories.STYLES))
            payload={"from":{"id":123},"chat":{"id":123},"text":"/story Runaway umbrella | neon"}
            server.webhook(dict(message=payload,update_id=33))
            self.assertEqual(server.lookup("tale-33")["edit"],"neon")
            payload["text"]="/script 4 | tomorrow 17:30 | Last Train | retro\nI ran."
            server.webhook(dict(message=payload,update_id=34))
            job=server.lookup("script-34")
            self.assertEqual(job["edit"],"retro")
            self.assertEqual(json.loads(job["script"])["lines"][0][1],"I ran.")
            payload["text"]="/story A kite | invalid"
            server.webhook(dict(message=payload,update_id=35))
            self.assertFalse(server.lookup("tale-35"))
            payload["text"]="/style masala"
            server.webhook(dict(message=payload,update_id=36))
            server.enqueue("draft-37",dict(topic="Outline"))
            payload["text"]="/story A missing ring"
            server.webhook(dict(message=payload,update_id=38))
            self.assertEqual(server.lookup("tale-38")["edit"],"masala")
            server.webhook(dict(message=payload,update_id=39))
            self.assertNotEqual(server.lookup("tale-39")["edit"],"masala")
        styles=[stories.daily_style(stories.START+timedelta(days=i)) for i in range(35)]
        for i in range(0,35,7):
            self.assertEqual(set(styles[i:i+7]),set(stories.STYLES))
        self.assertTrue(all(a!=b for a,b in zip(styles,styles[1:])))
        choices=stories.casting(dict(id="tale-1"))
        new=stories.casting(dict(id="tale-2",avoid=[" and ".join(choices)]))
        self.assertFalse(set(choices).intersection(new))
        self.graph.assert_not_called()

    def test_story_daily_snapshot_retry_and_unanswered_expiry(self):
        day=datetime(2027,1,1,11,45,tzinfo=server.IST)
        stamp=int(day.replace(hour=15,minute=0).timestamp())
        with patch.object(server,"dispatch"),patch.object(server,"inside_daily",return_value=(200,{})), \
             patch.object(server,"creator_queue",return_value=[]):
            for hour in (8,10,15,23):
                self.assertTrue(server.hourly(day.replace(hour=hour))[1]["story"]["outside_window"])
            info=server.hourly(day)[1]["story"]
            self.assertTrue(server.hourly(day+timedelta(hours=1))[1]["story"]["duplicate"])
        key=info["id"]
        self.assertEqual(server.lookup(key)["scheduled_at"],stamp)
        self.assertEqual(server.series_slot()["part"],1)
        self.assertEqual(server.evening_slot(day)["part"],1)
        with server.database() as db:
            rows=server.ig_week.calendar(db,day)
        self.assertEqual(sum(r["when"]==stamp for r in rows),1)
        self.assertEqual(len(rows),28)
        server.write(key,status="offered",message=240,deadline=stamp)
        with patch.object(server.time,"time",return_value=stamp):
            self.assertIn("no longer",server.decide_timed(key,"approve",240))
            server.timed_release("script-%")
            self.assertEqual(server.lookup(key)["status"],"expired")
        self.graph.assert_not_called()

    def test_creator_hour_rollover_retries_and_terminal_decisions(self):
        import creator_hour as show
        now=show.START.replace(hour=21,minute=45)
        with patch.object(server,"dispatch"):
            keys=server.creator_queue(now)
            self.assertEqual(len(keys),11)
            self.assertEqual(keys[0],"script-hour-20261223-2230")
            self.assertEqual(keys[-1],"script-hour-20261224-0830")
            self.assertEqual(server.creator_queue(now),[])
            self.assertEqual(server.series_slot()["part"],1)
            self.assertEqual(server.evening_slot(now)["part"],1)
            slots=[server.lookup(key)["scheduled_at"] for key in keys]
            self.assertTrue(all(b-a==3600 for a,b in zip(slots,slots[1:])))
            server.write(keys[0],status="failed",stage="voice")
            server.write(keys[1],status="failed",stage="preview")
            server.write(keys[2],status="rejected",decision="reject",message=83)
            server.write(keys[3],status="expired",message=84)
            self.assertEqual(server.creator_queue(now),[keys[0]])
            self.assertEqual(server.lookup(keys[2])["status"],"rejected")
            self.assertEqual(server.lookup(keys[3])["status"],"expired")
        self.graph.assert_not_called()

    def test_creator_hour_original_review_and_wakes(self):
        import creator_hour as show
        now=show.START-timedelta(minutes=45)
        item=show.write(0)
        stamp=int(show.START.timestamp())
        meta=dict(title=item["title"],caption=item["caption"],creator_hour=True,when="2026-12-23 13:30")
        video=self.video.read_bytes()
        digest=hashlib.sha256(video).hexdigest()
        delivery.telegram.return_value=dict(message_id=80)
        with patch.object(server,"datetime",wraps=datetime) as clock, \
             patch.object(server.time,"time",return_value=now.timestamp()), \
             patch.object(server,"inspect_video",return_value=dict(digest=digest,seconds=37.1,
                          caption=meta["caption"],bytes=len(video))),patch.object(delivery,"reserve_wake") as wake:
            clock.now.return_value=now
            self.assertEqual(server.script_preview(dict(meta,title="Reference"),digest,io.BytesIO(video),len(video))[0],400)
            code,info=server.script_preview(meta,digest,io.BytesIO(video),len(video))
            self.assertEqual(code,201)
            key=info["id"]
            wake.assert_called_once_with(stamp)
            self.assertEqual(key,show.identity(show.START))
            self.assertEqual(info["deadline"],stamp)
            with patch.object(server,"dispatch"):
                self.assertNotIn(key,server.creator_queue(now))
                self.assertEqual(server.creator_queue(now),[])
            self.assertIn("no longer",server.decide_timed(key,"approve",79))
            self.assertIn("scheduled",server.decide_timed(key,"approve",80))
            self.graph.assert_not_called()
        with patch.object(server.time,"time",return_value=stamp),patch.object(server,"render") as render:
            with server.database() as db:
                db.execute("DELETE FROM jobs WHERE status='queued'")
            server.timed_release("script-%")
            server.timed_release("script-hour-%")
            self.assertTrue(server.LOCK.acquire(timeout=5))
            server.LOCK.release()
            self.assertEqual(server.lookup(key)["status"],"posted")
            self.assertEqual(self.graph.call_count,4)
            render.assert_not_called()

    def test_inside_out_overnight_generation_and_catch_up(self):
        import inside
        day=datetime(2026,12,29,20,45,tzinfo=server.IST)
        slot=day.replace(day=30,hour=11)
        with patch.object(server,"dispatch"):
            self.assertTrue(server.inside_daily(day-timedelta(days=1))[1]["launch_week"])
            code,info=server.inside_daily(day)
            self.assertEqual(code,202)
            key=info["id"]
            self.assertEqual(key,"script-inside-2026-12-30")
            self.assertEqual(server.lookup(key)["scheduled_at"],int(slot.timestamp()))
            self.assertEqual(server.lookup(key)["part"],8)
            self.assertIsNone(server.lookup(key)["edit"])
            server.write(key,status="failed",stage="voice")
            self.assertTrue(server.inside_daily(day+timedelta(hours=1))[1]["retry"])
            server.write(key,status="rejected",stage="preview",message=172,decision="reject")
            self.assertTrue(server.inside_daily(slot.replace(hour=9))[1]["duplicate"])
            self.assertEqual(server.lookup(key)["status"],"rejected")
            self.assertTrue(server.inside_daily(slot)[1]["outside_window"])
            with server.database() as db:
                rows=server.ig_week.calendar(db,day)
            self.assertEqual([x["status"] for x in rows if x["when"]==slot.timestamp()],["rejected"])
        launch=[inside.write(inside.START+timedelta(days=i)) for i in range(7)]
        for key in ("obj","scene","title"):
            self.assertEqual(len(set(item[key] for item in launch)),7)
        self.assertTrue(all(len(item["lines"])==8 for item in launch))
        self.graph.assert_not_called()

    def test_inside_out_approval_survives_both_release_wakes(self):
        import inside
        slot=datetime(2026,12,23,11,45,tzinfo=server.IST)
        before=slot-timedelta(minutes=10)
        item=inside.write(slot.date())
        data=b"wind chime master"
        digest=hashlib.sha256(data).hexdigest()
        metadata=dict(title=item["title"],caption=item["caption"],inside=True,when="2026-12-23 11:45")
        with patch.object(server,"datetime",wraps=datetime) as clock, \
             patch.object(server.time,"time",return_value=before.timestamp()), \
             patch.object(server,"inspect_video",return_value=dict(seconds=30,digest=digest,
                         bytes=len(data),caption=item["caption"])),patch.object(delivery,"reserve_wake") as wake:
            clock.now.return_value=before
            delivery.telegram.return_value=dict(message_id=70)
            bad=dict(metadata,when="2026-12-23 15:00")
            self.assertEqual(server.script_preview(bad,digest,io.BytesIO(data),len(data))[0],400)
            code,info=server.script_preview(metadata,digest,io.BytesIO(data),len(data))
            self.assertEqual(code,201)
            key=info["id"]
            self.assertEqual(info["deadline"],slot.timestamp())
            wake.assert_called_once_with(int(slot.timestamp()))
            self.assertIn("no longer",server.decide_timed(key,"approve",69))
            self.assertIn("scheduled",server.decide_timed(key,"approve",70))
            self.assertEqual(server.timed_release("script-%")[0],200)
            self.graph.assert_not_called()
        with patch.object(server.time,"time",return_value=slot.timestamp()), \
             patch.object(server,"creator_queue",return_value=[]), \
             patch.object(server,"story_daily",return_value=(200,{"duplicate":True})):
            server.hourly(slot)
            server.timed_release("script-%")
            self.assertTrue(server.LOCK.acquire(timeout=5))
            server.LOCK.release()
            self.assertEqual(server.lookup(key)["status"],"posted")
            self.assertEqual(self.graph.call_count,4)
            self.assertEqual(server.timed_release("script-%")[0],200)

    def test_story_launch_upload_owns_day_and_cannot_post_before_three(self):
        import stories
        day=datetime(2026,12,23,11,30,tzinfo=server.IST)
        film=stories.launch(day.date())
        data=b"original film"
        digest=hashlib.sha256(data).hexdigest()
        meta=dict(when="2026-12-23 15:00",title=film["title"],caption=film["caption"],anthology=True)
        with patch.object(server,"datetime",wraps=datetime) as clock, \
             patch.object(server.time,"time",return_value=day.timestamp()), \
             patch.object(server,"inspect_video",return_value=dict(digest=digest,seconds=21,
                          caption=meta["caption"],bytes=len(data))),patch.object(delivery,"reserve_wake") as wake:
            clock.now.return_value=day
            delivery.telegram.return_value=dict(message_id=222)
            code,info=server.script_preview(meta,digest,io.BytesIO(data),len(data))
            self.assertEqual(code,201)
            self.assertTrue(server.story_daily(day)[1]["duplicate"])
            self.assertEqual(server.lookup(info["id"])["status"],"offered")
            wake.assert_called_once_with(info["scheduled_at"])
            self.assertIn("scheduled",server.decide_timed(info["id"],"approve",222))
            self.assertEqual(server.timed_release("script-%")[0],200)
            self.graph.assert_not_called()
        with patch.object(server.time,"time",return_value=info["scheduled_at"]):
            self.assertEqual(server.timed_release("script-%")[0],202)
            self.assertTrue(server.LOCK.acquire(timeout=5))
            server.LOCK.release()
            self.assertEqual(server.lookup(info["id"])["status"],"posted")
            self.assertEqual(server.timed_release("script-%")[0],200)
            self.assertEqual(self.graph.call_count,4)

    def test_script_part_exact_dialogue_time_and_command_access(self):
        now = datetime(2026,12,31,22,30,tzinfo=server.IST)
        text = "/script 2/7 | tomorrow 5:07 pm | AI class\nChintu: हो गया? | Done?\nBot: Yes!"
        payload = server.scripted.parse(text,now)
        when = datetime(2027,1,1,17,7,tzinfo=server.IST)
        self.assertEqual(payload["scheduled_at"],int(when.timestamp()))
        self.assertEqual(json.loads(payload["script"])["lines"],
                         [["chintu","हो गया?","Done?"],["bot","Yes!",None]])
        for wrong in ("today 17:00","2027-02-30 17:07","25:00","tomorrow 12:78 PM"):
            with self.assertRaises(ValueError):
                server.scripted.parse(text.replace("tomorrow 5:07 pm",wrong),now)
        for bad in (text.replace("2/7","8/7"),text.splitlines()[0],text+"\n"+"words "*100):
            with self.assertRaises(ValueError):
                server.scripted.parse(bad,now)
        with patch.object(server,"enqueue") as enqueue:
            server.webhook({"update_id":1,"message":{"from":{"id":44},"chat":{"id":123},"text":text}})
            enqueue.assert_not_called()

    def batch_source(self,count=30):
        day=datetime.now(server.IST).date()+timedelta(days=1)
        return "\n\n".join(
            f"/script {i+1}/30 | {day+timedelta(days=i)} 16:00 | Signal {i+1} | "
            + ("cinema | 25s" if not i else "comic")
            + f"\nVeyra: Signal {i+1} received.\nTavi: Stand by." for i in range(count))

    def import_draft(self,key,source=None,document=None):
        msg={"from":{"id":123},"chat":{"id":123}}
        if document:
            msg["document"]=document
        else:
            msg["text"]=source
        delivery.telegram.return_value={"message_id":key+500,"file_path":"documents/batch.txt"}
        server.webhook(dict(update_id=key,message=msg))
        bulk.IMPORTS.submit(lambda:None).result(timeout=5)
        with server.database() as db:
            return dict(db.execute("SELECT * FROM script_batches WHERE id=?",(str(key),)).fetchone())

    def batch_action(self,key,action,message=None):
        result=server.decide({"from":{"id":123},"message":{"chat":{"id":123},"message_id":message or key+500},
                              "data":f"batch:{key}:{action}"})
        bulk.IMPORTS.submit(lambda:None).result(timeout=5)
        return result

    def test_full_batch_draft_approval_and_individual_gates(self):
        source=self.batch_source()
        with patch.object(server,"dispatch") as dispatch,patch.object(delivery,"reserve_wake") as wake:
            draft=self.import_draft(101,source)
            self.assertEqual(draft["status"],"draft")
            summary=bulk.summary(json.loads(draft["preview"]))
            self.assertIn("Total: 30 · Valid: 30 · Failed: 0",summary)
            self.assertIn("Signal 30 · comic · 30s",summary)
            self.assertIn("Signal 1 · cinema · 25s",summary)
            self.assertIn("Approve All",delivery.telegram.call_args.kwargs["reply_markup"])
            self.assertFalse(server.lookup("script-bulk-101-1"))
            self.assertIn("no longer",self.batch_action(101,"approve",999))
            dispatch.assert_not_called()
            self.assertIn("Queued 30",self.batch_action(101,"approve"))
            self.assertIn("no longer",self.batch_action(101,"approve"))
            self.import_draft(101,source)
            dispatch.assert_called_once()
            wake.assert_not_called()
        with server.database() as db:
            jobs=db.execute("SELECT * FROM jobs WHERE id LIKE 'script-bulk-%' ORDER BY scheduled_at").fetchall()
        self.assertEqual(len(jobs),30)
        for n,job in enumerate(jobs,1):
            self.assertEqual(job["part"],n)
            self.assertEqual(json.loads(job["script"])["lines"][0][1],f"Signal {n} received.")
            self.assertEqual(job["scheduled_at"],jobs[0]["scheduled_at"]+(n-1)*86400)
            self.assertEqual(datetime.fromtimestamp(job["scheduled_at"],server.IST).strftime("%H:%M"),"16:00")
            self.assertEqual(job["duration"],25 if n==1 else 30)
            self.assertEqual(job["status"],"queued")
            self.assertIsNone(job["decision"])
            self.assertIsNone(job["message"])
        self.assertIn("no longer",server.decide_timed(jobs[0]["id"],"approve",601))
        self.graph.assert_not_called()

    def test_txt_utf8_edit_cancel_and_owner_only(self):
        data=("\ufeff"+self.batch_source().replace("\n","\r\n")).encode()
        doc=dict(file_name="scripts.TXT",file_id="remote",file_size=len(data))
        response=self.http.get.return_value.__enter__.return_value
        response.iter_content.return_value=[data[:32],data[32:]]
        server.webhook(dict(update_id=400,message={"from":{"id":456},"chat":{"id":123},"document":doc}))
        self.http.get.assert_not_called()
        draft=self.import_draft(102,document=doc)
        self.assertEqual(len(json.loads(draft["preview"])["entries"]),30)
        self.assertIn("Edit the TXT",self.batch_action(102,"edit"))
        self.assertEqual(delivery.telegram.call_args.args[0],"sendDocument")
        self.assertIn("no longer",self.batch_action(102,"approve"))
        self.import_draft(103,self.batch_source(2))
        self.assertIn("cancelled",self.batch_action(103,"cancel"))
        self.assertIn("no longer",self.batch_action(103,"approve"))
        self.assertFalse(server.lookup("script-bulk-103-1"))
        with self.assertRaises(ValueError):
            bulk.download(dict(doc,file_size=bulk.MAX_BYTES+1))

    def test_invalid_commands_continue_to_end_and_cannot_reserve(self):
        rows=bulk.split(self.batch_source())
        rows[2]=rows[2].replace("3/30","1/30")
        rows[3]=rows[3].replace(rows[3].split("|")[1],rows[0].split("|")[1])
        rows[4]=rows[4].replace("comic","invisible")
        rows[5]=rows[5].replace("16:00","25:09")
        rows[6]=rows[6].replace("comic","5s")
        rows[7]=rows[7].splitlines()[0]
        draft=json.loads(self.import_draft(105,"\n".join(rows))["preview"])
        text=bulk.summary(draft)
        self.assertIn("Valid: 24 · Failed: 6",text)
        self.assertIn("❌ 5/30",text)
        self.assertIn("30/30 · ",text)
        self.assertIn("Duplicate episode",text)
        self.assertIn("Duplicate IST",text)
        self.assertIn("invalid",self.batch_action(105,"approve"))
        self.assertFalse(server.lookup("script-bulk-105-1"))
        with self.assertRaises(ValueError):
            bulk.split(self.batch_source(31))

    def test_competing_batch_and_late_slot_conflicts_are_atomic(self):
        with patch.object(server,"dispatch"):
            self.import_draft(110,self.batch_source(3))
            self.import_draft(111,self.batch_source(3))
            self.assertIn("Queued 3",self.batch_action(111,"approve"))
            self.assertIn("reserved",self.batch_action(110,"approve"))
            self.assertFalse(server.lookup("script-bulk-110-1"))
            draft=self.import_draft(112,self.batch_source(3).replace("16:00","18:00"))
            self.assertIn("already submitted",draft["preview"])
            other=self.batch_source(3).replace("/30","/10").replace("16:00","17:05")
            self.import_draft(113,other)
            params=server.scripted.parse(bulk.split(other)[-1],datetime.now(server.IST))
            server.enqueue("script-199",params)
            self.assertIn("3/10",self.batch_action(113,"approve"))
            self.assertFalse(server.lookup("script-bulk-113-1"))
        self.graph.assert_not_called()

    def test_ensemble_aliases_directions_and_missing_art(self):
        text="""/script 7/30 | tomorrow 4 PM | The crossing | cinema | 30s
[CAST]
Tony Stark: pilot
Dr. Doom: rival
Peter Parker: visitor
[SCENE]
[00:00-00:04] Avengers headquarters. Wide. Tony left, Doom center, Peter right.
[00:04] Camera: close-up
Action: lightning
[DIALOGUE]
Narrator: The gate is open.
Tony (to Doom): Can you hear me?
Victor von Doom: [nods] Yes, Tony.
Spider-Man: What about me?"""
        params=server.scripted.parse(text,datetime.now(server.IST))
        item=json.loads(params["script"])
        self.assertEqual(list(item["cast"]),["Iron Man","Doctor Doom","Spider-Man"])
        self.assertEqual(item["addresses"][1],"Doctor Doom")
        self.assertEqual([r[1] for r in item["lines"]],["The gate is open.","Can you hear me?","Yes, Tony.","What about me?"])
        self.assertTrue(item["fan"])
        self.assertEqual(item["directions"][1]["at"],4)
        self.assertEqual(item["place"],"hq")
        with self.assertRaises(ensemble.MissingCast):
            ensemble.require_drawable(item)
        self.assertEqual(ensemble.hashtags(item),"#Marvel #IronMan #DoctorDoom #SpiderMan #FanTheory")
        self.assertEqual(ensemble.names("Thor, Loki, Captain America, Scarlet Witch, Doctor Strange, Wolverine, Deadpool and Thanos"),
                        ["Thor","Loki","Captain America","Scarlet Witch","Doctor Strange","Wolverine","Deadpool","Thanos"])

    def test_marvel_pause_survives_restart_and_resume_only_allows_new_submissions(self):
        def command(text):
            server.webhook(dict(update_id=200,message={"from":{"id":123},"chat":{"id":123},"text":text}))
        with patch.object(server,"dispatch"):
            source=self.batch_source(2).replace("Signal 1 |","Loki returns |")
            params=server.scripted.parse(bulk.split(source)[0],datetime.now(server.IST))
            with self.assertRaisesRegex(ValueError,"paused"):
                server.enqueue("script-199",params)
            command("/marvel resume")
            server.enqueue("script-199",params)
            server.write("script-199",status="needs_art")
            server.enqueue("script-198",server.scripted.parse(bulk.split(source)[1],datetime.now(server.IST)))
            command("/marvel pause")
            server.recover()
            self.assertEqual(server.lookup("script-199")["status"],"paused")
            self.assertEqual(server.lookup("script-198")["status"],"queued")
            self.import_draft(201,source.replace("2/30","3/30").replace("16:00","16:15"))
            self.assertIn("paused",self.batch_action(201,"approve"))
            self.assertFalse(server.lookup("script-bulk-201-3"))
            command("/marvel resume")
            self.assertIn("no longer",self.batch_action(201,"original"))
            self.assertIn("Queued 1 episode. 1 on hold",self.batch_action(201,"approve"))
            self.assertEqual(server.lookup("script-bulk-201-1")["status"],"needs_art")
            self.assertIn("#Loki",server.lookup("script-bulk-201-1")["caption"])
            self.assertEqual(server.lookup("script-bulk-201-3")["status"],"queued")
            self.assertEqual(server.lookup("script-199")["status"],"paused")
            self.assertIsNone(server.lookup("script-bulk-201-1")["decision"])
        self.graph.assert_not_called()

    def test_unavailable_cast_keeps_script_and_tags_without_images_or_substitution(self):
        source="""/script 1/30 | tomorrow 16:00 | Iron Man Returns | comic
[CAST]
Tony: original request
Doom: rival
Peter: visitor
[SCENE]
[00:00] Wide. Tony left, Doom center, Spider-Man right.
[DIALOGUE]
Tony (to Doom): Peter, wait!
Doom: Welcome back, Tony Stark.
Peter: Did I miss something?"""
        with server.database() as db:
            db.execute("UPDATE render_settings SET paused=0 WHERE name='marvel'")
        with patch.object(server,"render") as render:
            msg={"from":{"id":123},"chat":{"id":123},"text":source}
            server.webhook(dict(update_id=306,message=msg))
            card=delivery.telegram.call_args.kwargs
            self.assertNotIn("reply_markup",card)
            self.assertNotIn("/actor",card["text"])
            self.assertNotIn("PNG",card["text"])
            self.assertIn("#Marvel #IronMan #DoctorDoom #SpiderMan #FanTheory",card["text"])
            server.webhook(dict(update_id=307,message=dict(msg,text="",caption="/actor Tony",
                                                       document={"file_id":"test","mime_type":"image/png"})))
            self.http.get.assert_not_called()
            server.recover()
            render.assert_not_called()
        job=server.lookup("script-306")
        self.assertEqual(job["edit"],"comic")
        self.assertEqual(job["status"],"needs_art")
        self.assertIsNone(job["decision"])
        item=json.loads(job["script"])
        self.assertEqual(len(item["cast"]),3)
        self.assertEqual(item["lines"][0],["Iron Man","Peter, wait!",None])
        self.assertEqual(item["addresses"][0],"Doctor Doom")
        self.assertEqual(item["title"],"Iron Man Returns")
        self.assertIn("Tony left",item["directions"][0]["text"])
        self.graph.assert_not_called()

    def test_rejected_replacement_can_only_restore_a_paused_text_draft(self):
        command="/script 1/30 | tomorrow 16:00 | Elwin Returns | comic\nElwin: Wait!"
        params=server.scripted.parse(command,datetime.now(server.IST))
        with server.database() as db:
            db.execute("INSERT INTO script_batches(id,status,created) VALUES('held-script-42','original',unixepoch())")
        with patch.object(server,"dispatch"):
            server.enqueue("script-42",params)
            server.write("script-42",status="offered",message=808,digest="exact")
            names={"Elwin":"Iron Man"}
            self.assertEqual(server.restore_draft("script-42",808,"exact",names)[0],409)
            server.write("script-42",status="rejected",decision="reject")
            self.assertEqual(server.restore_draft("script-42",807,"exact",names)[0],409)
            self.assertEqual(server.restore_draft("script-42",808,"wrong",names)[0],409)
            self.assertEqual(server.restore_draft("script-42",808,"exact",names)[0],201)
            self.assertEqual(server.restore_draft("script-42",808,"exact",names)[0],409)
            self.assertEqual(server.lookup("script-42")["status"],"rejected")
            self.assertEqual(server.lookup("script-42")["script"],params["script"])
            self.assertIn("no longer",server.decide_timed("script-42","approve",808))
            job=server.lookup("script-42-restored")
            self.assertEqual(job["status"],"paused")
            self.assertEqual(job["scheduled_at"],params["scheduled_at"])
            self.assertIsNone(job["message"])
            self.assertIsNone(job["decision"])
            self.assertIn("Iron Man",job["topic"])
            self.assertIn("#IronMan",job["caption"])
        self.graph.assert_not_called()

    def test_delete_script_part_removes_only_older_unpublished_episodes_on_slot(self):
        stamp=1798108200
        cutoff=2000
        with patch.object(server,"dispatch"):
            with server.database() as db:
                for key,part,status,when,created in (("script-1a",1,"rejected",stamp,1000),
                                                     ("script-1b",1,"paused",stamp,1001),
                                                     ("script-1c",1,"posted",stamp,1002),
                                                     ("script-1d",1,"needs_art",stamp,2001),
                                                     ("script-2a",2,"rejected",stamp,1003),
                                                     ("script-1e",1,"rejected",stamp+60,1004)):
                    db.execute("""INSERT INTO jobs(id,topic,status,part,scheduled_at,script,created)
                                  VALUES(?,?,?,?,?,?,?)""",
                               (key,"Part %s"%part,status,part,when,'{"cast":{}}',created))
                db.execute("INSERT INTO script_batches(id,status,created) VALUES('held-script-1a','original',unixepoch())")
                db.execute("INSERT INTO script_batches(id,status,created) VALUES('held-script-1c','original',unixepoch())")
        code,listing=server.script_part_rows(1,stamp)
        self.assertEqual(code,200)
        self.assertEqual([r["id"] for r in listing["rows"]],["script-1a","script-1b","script-1c","script-1d"])
        self.assertEqual(server.delete_script_part(1,"bad",cutoff)[0],400)
        self.assertEqual(server.delete_script_part(1,stamp,None)[0],400)
        code,result=server.delete_script_part(1,stamp,cutoff)
        self.assertEqual(code,200)
        self.assertEqual({r["id"] for r in result["deleted"]},{"script-1a","script-1b"})
        self.assertEqual({r["id"] for r in result["kept"]},{"script-1c"})
        self.assertFalse(server.lookup("script-1a"))
        self.assertFalse(server.lookup("script-1b"))
        self.assertEqual(server.lookup("script-1c")["status"],"posted")
        self.assertEqual(server.lookup("script-1d")["status"],"needs_art")
        self.assertEqual(server.lookup("script-2a")["status"],"rejected")
        self.assertEqual(server.lookup("script-1e")["status"],"rejected")
        with server.database() as db:
            rows={r["id"] for r in db.execute("SELECT id FROM script_batches")}
        self.assertNotIn("held-script-1a",rows)
        self.assertIn("held-script-1c",rows)
        self.graph.assert_not_called()

    def test_story_hashtags_only_reflect_present_characters_and_context(self):
        reply=ensemble.parse("Mira: Are you there?\nVale: Kid, I can hear you.","A message")
        self.assertEqual(list(reply["cast"]),["Mira","Vale"])
        self.assertEqual(reply["addresses"],["Vale","Mira"])
        item=ensemble.parse("The green wizard Elwin walked five miles.","A return")
        self.assertEqual(item["cast"],{"Elwin":"green wizard"})
        self.assertFalse(ensemble.marvel("A vision of the thing I saw five miles away."))
        self.assertNotIn("#Marvel",ensemble.hashtags(item))
        legacy={"title":"A trip to Asgard","lines":[["narrator","Loki meets Thor.",None]]}
        self.assertEqual(ensemble.hashtags(legacy),"#Marvel #Loki #Thor #Asgard #FanTheory")

    def test_private_overflow_only_removes_verified_copies(self):
        import review_storage
        key="script-bulk-800-1"
        file=server.STATE/(key+".mp4")
        file.write_bytes(self.video.read_bytes())
        with server.database() as db:
            db.execute("""INSERT INTO jobs(id,status,message,scheduled_at,digest) VALUES
                          (?,'offered',300,unixepoch()+86400,?)""",(key,server.lookup("one")["digest"]))
        with patch.object(review_storage,"request") as req,patch.object(review_storage.shutil,"disk_usage") as disk:
            disk.return_value.free=40_000_000
            req.return_value.json.return_value={"public":False}
            remote=req.return_value.__enter__.return_value
            remote.iter_content.return_value=[b"wrong bytes"]
            with self.assertRaisesRegex(ValueError,"mismatch"):
                review_storage.reserve(server.STATE,server.database)
            self.assertTrue(file.is_file())
            self.assertFalse(server.lookup(key)["archived"])
            remote.iter_content.return_value=[file.read_bytes()]
            review_storage.reserve(server.STATE,server.database)
            self.assertFalse(file.exists())
            self.assertTrue(server.lookup(key)["archived"])
            with review_storage.master(server.lookup(key),server.STATE) as recovered:
                self.assertEqual(recovered.read_bytes(),self.video.read_bytes())
            self.assertFalse(recovered.exists())
            remote.iter_content.return_value=[b"tampered"]
            with self.assertRaisesRegex(ValueError,"changed"):
                with review_storage.master(server.lookup(key),server.STATE):
                    self.fail("Unverified remote file returned")
        self.graph.assert_not_called()

    def script_offer(self):
        message = dict(text="/script 1/3 | tomorrow 00:07 | Server crash\nMy server crashed!\nBot: Again?",
                       chat={"id":123},**{"from":{"id":123}})
        key = "script-222"
        def fake_render(job):
            data = b"exact preview"
            (server.STATE/(key+".mp4")).write_bytes(data)
            server.write(key,seconds=13,digest=hashlib.sha256(data).hexdigest(),caption="Sample")
        def telegram(method, **kwargs):
            if method=="sendVideo":
                self.assertIn("00:07 IST",kwargs["caption"])
                return dict(message_id=501,date=int(time.time()))
        with patch.object(server,"render",fake_render),patch.object(delivery,"telegram",side_effect=telegram) as send, \
             patch.object(delivery,"reserve_wake") as wake:
            for _ in range(2):
                server.webhook(dict(message=message,update_id=222))
            self.assertTrue(server.LOCK.acquire(timeout=5))
            server.LOCK.release()
            job = server.lookup(key)
            self.assertEqual(job["status"],"offered")
            self.assertEqual(job["deadline"],job["scheduled_at"])
            wake.assert_called_once_with(job["scheduled_at"])
            self.assertEqual(sum(call.args[0]=="sendVideo" for call in send.call_args_list),1)
        self.assertEqual(server.series_slot()["part"],1)
        self.assertEqual(server.evening_slot()["part"],1)
        return job

    def test_script_first_part_is_scheduled_not_immediate(self):
        job = self.script_offer()
        key = job["id"]
        query = {"from":{"id":123},"message":{"chat":{"id":123},"message_id":502},"data":"approve:"+key}
        self.assertIn("no longer",server.decide(query))
        query["message"]["message_id"] = 501
        self.assertIn("scheduled",server.decide(query))
        server.recover()
        with patch.object(server.time,"time",return_value=job["scheduled_at"]-1):
            self.assertEqual(server.timed_release("script-%")[0],200)
            self.graph.assert_not_called()
        with patch.object(server.time,"time",return_value=job["scheduled_at"]):
            self.assertEqual(server.chintu_release()[0],200)
            self.assertEqual(server.timed_release("script-%")[0],202)
            self.assertTrue(server.LOCK.acquire(timeout=5))
            server.LOCK.release()
            self.assertEqual(server.timed_release("script-%")[0],200)
            self.assertEqual(server.lookup(key)["status"],"posted")
            self.assertEqual(self.graph.call_count,4)

    def test_script_deadline_never_approves_on_late_callback(self):
        job = self.script_offer()
        with patch.object(server.time,"time",return_value=job["scheduled_at"]):
            self.assertIn("no longer",server.decide_timed(job["id"],"approve",501))
            server.timed_release("script-%")
            self.assertEqual(server.lookup(job["id"])["status"],"expired")
            self.graph.assert_not_called()

    def test_morning_and_evening_tracks_run_in_parallel_each_day(self):
        first=datetime(2026,12,23,8,0,tzinfo=server.IST)
        for i in range(12):
            day=first+timedelta(days=i)
            code, morning=server.daily(day)
            self.assertEqual(code,202)
            code, evening=server.evening(day.replace(hour=18,minute=30))
            self.assertEqual(code,202)
            self.assertEqual(evening["id"],"evening-"+day.date().isoformat())
            mrow, erow=server.lookup(morning["id"]),server.lookup(evening["id"])
            self.assertEqual((mrow["series_no"],mrow["part"]),(i//5,i%5+1))
            self.assertEqual((erow["series_no"],erow["part"]),(-1-i//5,i%5+1))
            self.assertEqual((mrow["status"],erow["status"]),("queued","queued"))
            server.write(morning["id"],status="rejected",message=1000+i)
            server.write(evening["id"],status="rejected",message=2000+i)
        self.assertEqual(server.series_slot()["part"],3)
        self.assertEqual(server.evening_slot(first+timedelta(days=11))["part"],3)
        self.graph.assert_not_called()


if __name__ == "__main__":
    unittest.main()
