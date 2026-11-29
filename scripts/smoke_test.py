# Functional smoke test. Run: DJANGO_ALLOWED_HOSTS=testserver,localhost PYTHONPATH=. python scripts/smoke_test.py
# WARNING: deletes all complaints in the current database. Use only on a throwaway DB.
import os, io, django
os.environ["DJANGO_SETTINGS_MODULE"]="config.settings"
django.setup()
from django.test import Client
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.core.cache import cache
from PIL import Image
from apps.complaints.models import *
from apps.executive.models import ExecProfile
cache.clear()
User=get_user_model()
for m in (Complaint,Message,Evidence,Activity): m.objects.all().delete()
User.objects.filter(username__in=["admin1","off1","off2"]).delete()
def mk(u,role,cats=()):
    x=User.objects.create_user(u,password="Str0ng-Pass-123",first_name=u.title())
    p=ExecProfile.objects.create(user=x,role=role,must_change_password=False); p.portfolio.set(cats); return x
cat=list(Category.objects.all())
admin=mk("admin1","admin"); admin.is_superuser=admin.is_staff=True; admin.save()
o1=mk("off1","officer",[cat[0]]); o2=mk("off2","officer",[cat[1]])

c=Client()
for url in ["/","/complaints/new/","/track/","/guide/","/assistant/","/announcements/","/map/","/directory/","/feedback/","/privacy/","/contact/","/desk/login/"]:
    r=c.get(url); print(url,r.status_code)
img=io.BytesIO(); Image.new("RGB",(50,50),"red").save(img,"JPEG")
r=c.post("/complaints/new/",{"category":cat[0].pk,"subject":"No water in hostel","description":"There has been no running water for three days in block C.","urgency":"urgent","identity":"anonymous","evidence":[SimpleUploadedFile("a.jpg",img.getvalue(),"image/jpeg")]})
print("submit",r.status_code,r["Location"]); ref=r["Location"].split("/")[2]; 
r=c.get(r["Location"]); print("detail",r.status_code,"Complaint received" in r.content.decode())
# bad uploads
r=c.post("/complaints/new/",{"category":cat[0].pk,"subject":"Fake file test","description":"x"*30,"urgency":"routine","identity":"anonymous","evidence":[SimpleUploadedFile("a.jpg",b"not an image","image/jpeg")]}); print("fake jpg rejected:",r.status_code==200 and "genuine" in r.content.decode())
r=c.post("/complaints/new/",{"category":cat[0].pk,"subject":"Hi","description":"short","urgency":"routine","identity":"identified"}); print("validation:",r.status_code)
# tracking
r=c.post("/track/",{"reference":ref.lower().replace("-"," ")}); print("track norm",r.status_code,r.get("Location"))
r=c.post("/track/",{"reference":"UD-AAAA-BBBB-CCCC"}); print("bad ref",r.status_code)
# exec
e=Client(); r=e.get("/desk/cases/"); print("anon desk ->",r.status_code,r["Location"])
r=e.post("/desk/login/",{"username":"off2","password":"Str0ng-Pass-123"}); print("login off2",r.status_code)
cx=Complaint.objects.get(reference=ref)
r=e.get(f"/desk/cases/{ref}/"); print("off2 (other portfolio) sees case:",r.status_code)
r=e.get("/desk/cases/"); print("off2 list ok", r.status_code, ref in r.content.decode())
ev=cx.evidence.first(); print("off2 evidence",e.get(f"/desk/evidence/{ev.pk}/").status_code)
e1=Client(); e1.post("/desk/login/",{"username":"off1","password":"Str0ng-Pass-123"})
r=e1.get(f"/desk/cases/{ref}/"); print("off1 sees:",r.status_code)
r=e1.get(f"/desk/evidence/{ev.pk}/"); print("off1 evidence",r.status_code,r["Content-Type"])
r=e1.get("/desk/"); print("overview",r.status_code)
for u in ["/desk/urgent/","/desk/mine/","/desk/cases/?partial=1&q=water","/desk/analytics/","/desk/announcements/","/desk/team/","/desk/activity/","/desk/feedback/"]:
    print(u,e1.get(u).status_code)
r=e1.post(f"/desk/cases/{ref}/message/",{"kind":"exec","body":"We are looking into it.","await_reply":"1"},HTTP_REFERER="/")
r=e1.post(f"/desk/cases/{ref}/message/",{"kind":"note","body":"Check with Hall warden"})
r=e1.post(f"/desk/cases/{ref}/urgency/",{"urgency":"emergency"})
r=e1.post(f"/desk/cases/{ref}/assign/",{"assignee":o1.pk,"note":""}); 
r=e1.post(f"/desk/cases/{ref}/assign/",{"assignee":o2.pk,"note":"Academic side, please handle"}); print("refer ->",r.status_code)
print("off1 after referral (portfolio still)",e1.get(f"/desk/cases/{ref}/").status_code)
r=c.get(f"/track/{ref}/"); t=r.content.decode()
print("student sees reply:","We are looking into it" in t,"| sees note:", "Check with Hall warden" in t,"| exec name leak:", "Off1" in t or "Off2" in t, "| waiting:", "waiting for your reply" in t.lower())
r=c.post(f"/track/{ref}/reply/",{"body":"Thanks, here is more info."}); print("followup",r.status_code)
cx.refresh_from_db(); print("status after student reply:",cx.status)
print("student admin-only 403:",c.get("/desk/team/").status_code)
r=e1.get("/desk/team/"); print("officer team ->",r.status_code)
a=Client(); a.post("/desk/login/",{"username":"admin1","password":"Str0ng-Pass-123"})
for u in ["/desk/team/","/desk/activity/","/desk/analytics/","/desk/analytics/export.csv"]: print("admin",u,a.get(u).status_code)
r=a.post("/desk/announcements/new/",{"title":"Welcome freshers","body":"Orientation starts soon.","is_published":"on"}); print("announce",r.status_code)
print("public sees announcement:","Welcome freshers" in c.get("/announcements/").content.decode())
r=a.post(f"/desk/cases/{ref}/status/",{"status":"resolved"}); print("resolve",r.status_code)
r=c.post(f"/track/{ref}/reply/",{"body":"more"}); print("reply after resolved redirect",r.status_code)
print("assistant (no key):",b"".join(c.post("/assistant/ask/",'{"messages":[{"role":"user","content":"how to track"}]}',content_type="application/json").streaming_content)[:80])
r=c.post("/feedback/",{"kind":"portal","rating":"5","message":"Great portal indeed"}); print("feedback",r.status_code)
print("verbs:",sorted(set(Activity.objects.values_list("verb",flat=True))))
