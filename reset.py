"""Planning policies shared by Home, Sunday Reset and the other views."""
from collections import Counter
from datetime import date
import re

from planner import DAY, Item

GROUPS = ("Needs attention now","Prepare for tomorrow","Later this week","Optional","Needs clarification")
BILLS = ("Overdue unpaid","Upcoming payments","Optional purchases","Paid","Unknown amounts")
DEFAULTS = ("Math","Art","Violin","Music","English","Swimming","")
ROLES = ("mom","dad","either","child")
WORDS = {
    "Pajamas":"Prepare pajamas for school",
    "Crazy hair":"Prepare for Crazy Hair Day",
    "Favorite color":"Prepare favorite-color outfits",
    "School colors":"Set out clothes in school colors",
    "Cozy sweater":"Set out a cozy sweater for school",
    "Buy A4 sketch pads":"Buy one A4 sketch pad per child",
    "Pack 20 counters per child":"Pack 20 buttons or dry beans per child",
    "Finish page 3 and practice making ten":"Finish the top row of page 3 and show two ways to make ten",
    "Send labeled ice photo board":"Arrange the ice photos in order, label the plates and send the board",
    "Send paper towel display board":"Send the paper towel board with results on the left and conclusion on the right",
}


def wording(x):
    return WORDS.get(x.title,x.title)


def owner(x,p):
    return p.get("owner:"+x.key,"")


def state_of(x,p,ref):
    if p.get("dismiss:"+x.key)=="1":
        return "Dismissed"
    if p.get(x.key)=="1":
        return "Completed"
    if p.get("wake:"+x.key,"")>ref.isoformat():
        return "Snoozed"
    if p.get("restore:"+x.key)=="1":
        return "Overdue" if x.day and x.day<ref else "Upcoming" if x.day else "Undated"
    if x.superseded or (x.expiry and x.expiry<ref and x.policy!="Confirm"):
        return "Archived"
    if x.kind=="Optional":
        return "Archived" if x.day and x.day<ref else "Optional"
    if x.day and x.day<ref:
        if x.policy=="Ongoing" or (x.expiry and x.expiry>=ref) or not x.ids:
            return "Overdue"
        return "Needs confirmation"
    return "Upcoming" if x.day else "Undated"


def priority(x,ref):
    if x.kind=="Optional":
        return GROUPS[3]
    if not x.day or x.kind=="Review":
        return GROUPS[4]
    if x.day<=ref:
        return GROUPS[0]
    return GROUPS[1] if x.day==ref+DAY else GROUPS[2]


def focus(items,ref):
    """Keep older outstanding deadlines in a visible, separately counted backlog."""
    def rank(x):
        if x.day<ref:
            return -1
        if x.day==ref and x.kind!="Optional":
            return 0
        if x.day==ref+DAY and x.kind!="Optional":
            return 1
        if x.day==ref+DAY:
            return 2
        if x.day and x.day>ref and x.kind!="Optional":
            return 3
        return 4
    near=[x for x in items if x.day and x.day<=ref+DAY*6]
    near.sort(key=lambda x:(rank(x),x.day,x.start if x.start is not None else 1440))
    return near[:min(5,max(3,sum(rank(x)<=2 for x in near)))]


def expense(x,p,ref):
    if p.get(x.key)=="1":
        return BILLS[3]
    if x.amount is None:
        return BILLS[4]
    if x.status=="Estimate" or "optional" in x.basis.lower():
        return BILLS[2]
    return BILLS[0] if x.day and x.day<ref else BILLS[1]


def proposals(items,p,conflicts):
    """Balance active family workload. Leave existing choices untouched."""
    def effort(x):
        return 2 if x.kind in ("Homework","Practice","Pickup","Shopping") else 1
    counts=Counter()
    for x in items:
        counts[owner(x,p)]+=effort(x)
    daily=Counter((x.day,owner(x,p)) for x in items if owner(x,p))
    busy={a.day for k,(a,b) in conflicts.items() if p.get(k)!="1"}
    slots=Counter((x.day,x.start,owner(x,p)) for x in items if owner(x,p) and x.start is not None)
    result={}
    for x in sorted(items,key=lambda x:(x.day not in busy,x.kind=="Optional",-effort(x),x.day or date.max)):
        if owner(x,p):
            continue
        def score(role):
            unavailable=x.start is not None and slots[x.day,x.start,role]>0
            load=daily[x.day,role] if x.day in busy else 0
            return unavailable,counts[role]+load,counts[role],daily[x.day,role]
        role=min(ROLES[:2],key=score)
        counts[role]+=effort(x)
        daily[x.day,role]+=1
        slots[x.day,x.start,role]+=1
        result[x.key]=role
    return result


def activity_name(title):
    text=title.lower()
    for name,pattern in zip(DEFAULTS, ("math","art","violin|instrument","music","english","swim[a-z]*")):
        if re.search(r"\b(?:"+pattern+r")\b",text):
            return name
    return title


def activities(start,p,events):
    """Merge weekly defaults and actual dated notices. Never presume start times."""
    result=[]
    known={activity_name(p.get(f"class:{i}",v)) for i,v in enumerate(DEFAULTS)} | set(DEFAULTS)
    for i in range(7):
        d=start+i*DAY
        label=p.get(f"class:{d.weekday()}",DEFAULTS[d.weekday()])
        name=activity_name(label)
        actual=[x for x in events if x.day==d and activity_name(x.title) in known]
        if label and not any(activity_name(x.title)==name for x in actual):
            result.append(Item(f"weekly:{d}",label,"Both",d,"Activity",status="Weekly"))
        result.extend(actual)
    return result
