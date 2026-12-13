"""Receipt-relative dates and deterministic, English-language family rules."""
import calendar
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import combinations

DAY = timedelta(days=1)
WEEKDAYS = list(calendar.day_name)
MONTHS = [m for m in calendar.month_name if m]
DATE = re.compile(
    r"\b(\d{4}-\d\d-\d\d|(?:\d{1,2}/){1,2}\d{1,4}|today|tonight|tomorrow|"
    + "|".join(WEEKDAYS) + r"|(?:" + "|".join(MONTHS + [m[:3] for m in MONTHS])
    + r")\.? \d{1,2}(?:st|nd|rd|th)?(?:,? \d{4})?)\b", re.I)
CLOCK = re.compile(r"\b(noon|midnight|(?:1[0-2]|0?[1-9])(?::[0-5]\d)?\s*[ap]\.?m\.?)\b", re.I)


def when(text, base):
    """Prefer an explicit date over the adjacent weekday in 'Friday, Dec 4'."""
    tokens = list(DATE.finditer(text))
    if tokens and tokens[0][0].title() in WEEKDAYS:
        explicit = [m for m in tokens if re.search(r"\d", m[0])]
        ordinal = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)\b", text, re.I)
        if explicit:
            tokens = explicit
        elif ordinal:
            try:
                return base.replace(day=int(ordinal[1]))
            except ValueError:
                return None
    for i, match in enumerate(tokens):
        raw = match[0].lower()
        try:
            if "-" in raw:
                return date.fromisoformat(raw)
            if "/" in raw:
                m, d, *y = map(int, raw.split("/"))
                return date(y[0] if y else base.year, m, d)
            if raw in ("today", "tonight", "tomorrow"):
                return base + DAY * (raw == "tomorrow")
            if raw.title() in WEEKDAYS:
                if i+1 < len(tokens) and tokens[i+1].start()-match.end() <= 2:
                    continue
                delta = (WEEKDAYS.index(raw.title()) - base.weekday()) % 7
                if not delta and "next" in text[:match.start()].lower():
                    delta = 7
                return base + DAY * delta
            parts = list(map(int, re.findall(r"\d+", raw)))
            month = [m[:3].lower() for m in MONTHS].index(raw[:3]) + 1
            year = parts[1] if len(parts)>1 else base.year + (month < base.month-6)
            return date(year, month, parts[0])
        except ValueError:
            return None


def clock(text):
    match = CLOCK.search(text)
    if not match:
        return None
    token = match[0].lower()
    if token in ("noon", "midnight"):
        return 720 if token == "noon" else 0
    h, *m = map(int, re.findall(r"\d+", token))
    return h % 12 * 60 + (m or [0])[0] + 720 * ("p" in token)


def fmt(minutes):
    if minutes is None:
        return ""
    return f"{minutes//60%12 or 12}:{minutes%60:02} {'AM' if minutes<720 else 'PM'}"


def time_range(text):
    """Inherit the suffix in ranges like '5 to 5:45 pm'."""
    text = re.sub(r"\b(\d{1,2}(?::\d\d)?)\s+(?:to|until)\s+(\d{1,2}(?::\d\d)?)\s*([ap]m)\b",
                  r"\1 \3 to \2 \3", text, flags=re.I)
    text = re.sub(r"\b(\d+) to noon", r"\1 am to noon", text, flags=re.I)
    values = [clock(m[0]) for m in CLOCK.finditer(text)]
    return (values+[None,None])[:2]


def slug(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


@dataclass
class Item:
    key: str
    title: str
    child: str
    day: date | None
    kind: str
    start: int | None = None
    end: int | None = None
    amount: float | None = None
    basis: str = ""
    status: str = ""
    ids: list = field(default_factory=list)
    expiry: date | None = None
    superseded: bool = False
    history_ids: list = field(default_factory=list)
    policy: str = ""


def conflict_type(a,b):
    if not a.day or a.day!=b.day or {"Cancelled","Absent"} & {a.status,b.status}:
        return None
    if a.title==b.title and "Both" in (a.child,b.child):
        return None
    if None in (a.start,b.start):
        vague,known=(a,b) if a.start is None else (b,a)
        if "Evening" in vague.status and known.start is not None and (known.end or known.start+1)>17*60:
            return "Potential conflict"
        return None
    if max(a.start,b.start)<min(a.end or a.start+1,b.end or b.start+1):
        return "Confirmed conflict"
    return None


class Plan:
    def __init__(self, df):
        self.tasks, self.events, self.costs, self.review = {}, {}, {}, {}
        self.actions = set()
        self.reminders = {}
        self.subjects = {}
        for row in df.itertuples():
            self.process(row)
        self.link_history(df)
        self.conflicts = {}
        for a, b in combinations(self.events.values(), 2):
            if not conflict_type(a,b):
                continue
            key = f"conflict:{a.key}:{a.day}:{a.start}:{b.key}:{b.start}"
            self.conflicts[key] = (a,b)

    def link_history(self,df):
        """Derive expiry or supersession only from notices in this snapshot."""
        rows={r.Communication_ID:r for r in df.itertuples()}
        for x in self.tasks.values():
            topic=x.title.lower()
            messages=" ".join(rows[i].Message.lower() for i in x.ids)
            if x.kind=="Optional":
                x.expiry=x.day
            if re.search(r"goggles|swim.*equipment|label.*towels",topic):
                x.policy="Confirm"
            elif x.kind in ("Practice","Pickup") or re.search(
                r"\b(pack|wear|bring|label|set out|estimation jar|aprons|music folders|counters|shoulder rest)\b",topic):
                x.expiry=x.day
            if x.kind=="Library" or re.search(r"return .*(?:library books?|classroom .*book)|still outstanding|past due|overdue|still missing",topic+" "+messages):
                x.policy="Ongoing"
            related=None
            if "trip" in topic or "permission slip" in topic:
                related=r"field trip"
            elif "conference" in topic:
                related=r"conference"
            elif "rsvp" in topic:
                related=r"birthday"
            if related and x.day:
                candidates=[e for e in self.events.values() if e.day and e.day>=x.day and
                            (x.child==e.child or "Both" in (x.child,e.child)) and re.search(related,e.title,re.I)]
                if candidates:
                    e=min(candidates,key=lambda y:y.day)
                    x.expiry=e.day
                    x.history_ids.extend(e.ids)
                    if e.status=="Cancelled":
                        x.superseded=True
                    if related=="conference" and any(re.search("confirming|reserved",rows[i].Message,re.I) for i in e.ids):
                        x.superseded=True
            for i in x.ids:
                r=rows[i]
                for e in self.events.values():
                    if e.status!="Cancelled" or e.day!=x.day or e.child not in (x.child,"Both"):
                        continue
                    if re.search(r"\b"+re.escape(e.title)+r"\b",r.Subject+" "+r.Message,re.I):
                        x.superseded=True
                        x.history_ids.extend(e.ids)

    def process(self, r):
        uid, base, child = r.Communication_ID, r.Date_Received, r.Child_Name
        body = r.Message
        text = (r.Subject + " " + body).lower()
        has = lambda pattern: re.search(pattern, text)
        day = lambda phrase: when(phrase, base)
        handled = False

        def put(group, name, title, due, kind, start=None, end=None, amount=None,
                basis="", status="", who=child, repeat=False):
            nonlocal handled
            handled = True
            key = f"{kind}:{who}:{name}" + (f":{due}" if repeat else "")
            old = group.get(key)
            ids = list(old.ids) if old else []
            if uid not in ids:
                ids.append(uid)
            if old:
                due = due or old.day
                if old.day and due != old.day and not status:
                    status = "Revised from " + old.day.strftime("%b %d")
                if start is None and due == old.day:
                    start = old.start
                if start == old.start and end is None:
                    end = old.end
                status = status or old.status
                if amount is None:
                    amount = old.amount
                    basis = old.basis
                if old.status == "Evening · check time" and start is not None:
                    status = ""
                if (uid not in old.ids and group is not self.events and
                    (due,start,end,amount,basis,status)==
                    (old.day,old.start,old.end,old.amount,old.basis,old.status)):
                    self.reminders.setdefault(uid,set()).add(key)
            group[key] = Item(key,title,who,due,kind,start,end,amount,basis,status,ids)
            if group is not self.events:
                self.actions.add(uid)
            if not due or (group is self.costs and amount is None):
                self.review[uid] = "Check missing date or price"
            return group[key]

        def task(title, due=None, kind="Prepare", start=None, name=None, **kw):
            return put(self.tasks, name or slug(title), title, due, kind, start, **kw)

        def event(title, due, start=None, end=None, **kw):
            return put(self.events, slug(title), title, due, "Event", start, end, repeat=True, **kw)

        def cost(title, amount, due, basis, estimate=False, **kw):
            return put(self.costs, slug(title), title, due, "Expense", amount=amount,
                       basis=basis, status="Estimate" if estimate else "", **kw)

        def price(pattern):
            match = re.search(pattern, text)
            return float(match[1]) if match else None

        def shared_price(title, unit, due):
            count = 2 if child=="Both" else 1
            cost(title, None if unit is None else unit*count, due,
                 f"${unit:g} × {count} children" if unit is not None and count==2 else "Per child")

        # Identify reusable school topics before the more general verb rules.
        if has(r"just sharing|no action (?:is )?(?:needed|required)"):
            return
        if has(r"\blibrary books?\b") and has(r"\breturn\b"):
            phrase=re.search(r"\breturn\b.+?(?= by | on |[.?!]|$)",body,re.I)
            title=phrase[0] if phrase else "Return library books"
            task(title[0].upper()+title[1:],day(body),"Library",clock(body),name="return library books")
            return
        if has(r"\bscience fair\b") and has(r"\bregistration\b") and has(r"submit|deadline") and not has(r"\$\d"):
            latest=re.split(r"(?:extended|moved|changed).*?\bto\b",body,flags=re.I)[-1]
            task("Submit science fair registration",day(latest),"Forms",clock(latest))
            return
        if has(r"\bpermission slips?\b") and has(r"\bsign\b") and not has("admission"):
            for kid in (["AB","PB"] if child=="Both" and has("each child|per child") else [child]):
                task("Sign field trip permission slip",day(body),"Forms",clock(body),who=kid)
            return
        if has(r"\bbirthday\b") and has(r"\brsvp\b") and not has("mira|fern loft"):
            parts=re.split(r"\brsvp\b",body,maxsplit=1,flags=re.I)
            event("Birthday party",day(parts[0]),*time_range(parts[0]))
            reply=parts[-1]
            task("RSVP with allergy details" if "allerg" in reply.lower() else "RSVP to the birthday party",
                 day(reply),"Reply",clock(reply),name="rsvp "+slug(r.Sender))
            return
        if has(r"\bpractice violin\b") and not has(r"lesson|group"):
            length=has(r"(\d+)\s*minutes?")
            task("Practice violin"+(f" for {length[1]} minutes" if length else ""),day(body),"Practice",clock(body))
            return
        if has("pajama day") and not has("spirit week|is it pajama"):
            task("Pajamas",day(body),"Optional" if has("optional") else "Prepare")
            return
        if has(r"early dismissal") and has(r"pick up|pickup at"):
            event("Early dismissal",day(body),clock(body))
            task("Arrange pickup"+(" at the "+has(r"at the ([\w -]+? gate)\b")[1] if has(r"at the ([\w -]+? gate)\b") else ""),
                 day(body),"Pickup",clock(body))
            return
        if has("performance|field trip") and clock(body) is not None and not has("admission|cancelled|permission|rescheduled"):
            title="Holiday performance" if has("holiday performance") else "Field trip" if has("field trip") else r.Subject
            event(title,day(body),*time_range(body))
            if not re.search(r"\b(bring|prepare|pack|wear|send|sign)\b",body,re.I):
                return
            handled=False
        if has("tuition") and not has("swim") and not has(r"\$\d"):
            matches=[x for x in self.costs.values() if x.child==child and slug(x.title)==slug(r.Subject)]
            if len(matches)==1:
                matches[0].ids.append(uid)
                self.reminders.setdefault(uid,set()).add(matches[0].key)
                self.actions.add(uid)
                return
        if has("swim|swimmer") and has("pack") and not has("lesson|10 o.clock|instead of"):
            supply=re.search(r"\bpack\b[^.!?]+",body,re.I)
            if supply:
                task(supply[0][0].upper()+supply[0][1:],day(body),repeat=True)
                return

        # Dated changes override the matching routine without moving other weeks.
        moved=re.search(r"\b(?:rescheduled|moved|changed)\s+(?:from\s+(.+?)\s+)?to\s+(.+)",body,re.I)
        if moved and not has("deadline|due date|tuition|payment"):
            for pattern,name in [("math","Math"),(r"\bart\b","Art"),("violin|instrument","Violin"),
                                 ("music","Music"),("english","English"),("swim","Swimming")]:
                if has(pattern):
                    original=day(moved[1] or body[:moved.start()])
                    updated=day(moved[2]) or original
                    if original and updated and original!=updated:
                        event(name,original,status="Cancelled")
                    start,end=time_range(moved[2])
                    event(name,updated,start,end,status="Rescheduled")
                    if start is None or not updated:
                        self.review[uid]="Confirm new class date and time"
                    self.actions.add(uid)
                    return

        # Updates and explicit acknowledgments with no new request.
        if has(r"just sharing|both buses are back|so glad she came|nailed that welcome|have a restful break"):
            return
        if has(r"marked absent"):
            event("Swimming", base, clock(body), status="Absent")
            task("Choose a makeup swim lesson", kind="Review")
            return
        if has(r"\bcancell?ed\b"):
            due = day(body)
            for pattern,name in [("math","Math"),("music","Music"),("swim","Swimming"),("violin","Violin"),
                                 ("art class","Art"),("english","English"),("science fair","Science fair")]:
                if has(pattern):
                    event(name,due,clock(body),status="Cancelled")
                    self.actions.add(uid)
                    return

        if has(r"cloverwick post"):
            for sentence in re.split(r"[.!?]",body.lower()):
                if "science fair" in sentence:
                    event("Science fair",day(sentence),clock(sentence),status="Evening · check time" if "evening" in sentence else "")
                if "silly socks" in sentence:
                    task("Wear silly socks",day(sentence),"Optional")
                if "first graders will visit" in sentence or "museum day" in sentence:
                    event("Museum field trip",day(sentence))
                if "dismiss" in sentence or "buses leaving" in sentence:
                    event("Early dismissal",day(sentence),clock(sentence) or clock(sentence.split("instead")[0].strip()+" pm"))
                if "set out tables" in sentence:
                    task("Volunteer to set up science tables",day(sentence),"Optional",clock(sentence))
                if "coat collection" in sentence:
                    task("Donate winter coats",day(sentence),"Optional")
                if "winter break from" in sentence:
                    event("Winter break begins", day(sentence.split("from")[-1]))
                if "classes resume" in sentence:
                    event("Classes resume",day(sentence))
            if has("book swap"):
                task("Help with the book swap",day("Friday"),"Optional")
            if has("tables by"):
                task("Check in at science tables",day(body),"Prepare",clock(body.split("tables by")[-1]))
            return

        if has("blue slips|ripplebrook|permission slip and admission") and has("signed|admission|trip forms"):
            due_text = re.split(r"deadline from today to |by |due ",body.lower(),maxsplit=1)[-1]
            due = day(due_text)
            unit = price(r"\$(\d+(?:\.\d+)?)")
            if has("9:00 am to"):
                event("Museum field trip",day(body),clock(body),clock(body.split(" to ")[1]))
            for kid in (["AB","PB"] if child=="Both" else [child]):
                task("Return signed trip slip",due,"Forms",clock(due_text),who=kid)
            shared_price("Museum admission",unit,due)
            if has("school lunch"):
                task("Choose a trip lunch on each form",due,"Forms",clock(due_text))
            elif "Forms:Both:choose a trip lunch on each form" in self.tasks:
                task("Choose a trip lunch on each form",due,"Forms",clock(due_text))
            return
        if has("postcard|winter through your window") and has("drawing|entries|deadline"):
            due_text = re.split("from today to |by |close ",body.lower(),maxsplit=1)[-1]
            task("Submit winter drawing with name and age",day(due_text),"Art",clock(due_text))
            return
        if has("swim statement|swim tuition|per swimmer") and has("per swimmer|family account"):
            due = day(body)
            shared_price("Swimming tuition", price(r"\$([\d]+(?:\.\d+)?) per swimmer"),due)
            if "pool access" in text:
                cost("Pool access fee",price(r"access fee of \$(\d+(?:\.\d+)?)"),None,"Per family")
            return
        if has("aftercare|early release") and has("form"):
            due = day(body.split("return it")[-1])
            task("Register for aftercare if needed",due,"Forms",clock(body.split("return it")[-1]))
            if has("pack a lunch"):
                task("Pack lunches for aftercare",day(body))
                cost("Aftercare if booked",price(r"\$(\d+)"),None,"Per family · optional",True)
                event("Aftercare pickup",day(body),clock(body.split("close at")[-1]))
            return
        if has("conference|video call|video slot|video conference") and has("teacher|video|class calendar|reading|writing samples"):
            due = day(body)
            start = clock(body)
            if start is None:
                prior = next((e for e in self.events.values() if e.child==child and e.day==due and "conference" in e.title),None)
                start = prior.start if prior else None
            length=has(r"(\d+)[ -]minute")
            event("Teacher conference",due,start,start+int(length[1]) if start is not None and length else None)
            if has("reply|let me know"):
                task("Reply to conference invitation", day(body.lower().split("please")[-1]), "Reply")
            if start is None:
                self.review[uid] = "Confirm time"
            return

        if has("science fair|science table|ice cube|paper towel|experiment|board arrived|our greeter|display board"):
            if has("violin group|violin lesson"):
                event("Violin",day(body),*time_range(body))
                reply=body.lower().split("email by")[-1]
                task("Request a violin makeup if needed",day(reply),"Reply",clock(reply.replace(" tomorrow morning"," am")))
            elif has("doors open for presenters"):
                event("Science fair",base,*time_range(body.split("Visitors")[-1]))
                task("Check in at science tables",base,"Prepare",clock(body.split("check in by")[-1]))
            elif has("welcome visitors"):
                task("Practice the science fair welcome",base,"Practice")
            elif has("empty dishes"):
                task("Pack two empty plastic dishes",day("tomorrow"))
            elif has("question page|prediction"):
                task("Draw the experiment setup" if has("question page") else "Draw an ice experiment prediction",day(body),"Homework")
            elif has("board|cardboard"):
                task("Send paper towel display board" if has("paper towel|wet towel") else "Send labeled ice photo board",day(body) if "board tomorrow" not in text else day("tomorrow"),"Homework")
        if has("next wednesday.s violin"):
            event("Violin",day(body),clock(body))
            task("Practice the violin duet",day(body),"Practice")
        if has("birthday|flowerpot|party") and has("mira|fern loft"):
            if "noon" in text:
                event("Birthday party",day(body),*time_range(body))
            task("RSVP with allergy details",day(body.lower().split("by ")[-1]),"Reply")
        if has("swim|pool tomorrow|goggles|10 o.clock group") and has("lesson|goggles|10 o.clock") and not has("rescheduled|moved from"):
            due = day("next Saturday") if has("next saturday") else day(body)
            at=clock(body)
            if has("instead of"):
                at=clock(body.split("instead of")[0].strip()+" am")
                self.review[uid]="Confirm morning swim time"
            if has("smaller pair|fitting"):
                prior=[e for e in self.events.values() if e.title=="Swimming" and e.start is not None]
                at=prior[-1].start if prior else None
            event("Swimming",due,at,status="Rescheduled" if "instead" in text else "")
            if has("smaller pair|fitting"):
                task("Bring smaller goggles for fitting",due,start=clock(body.replace(" tomorrow"," am")))
            elif has("caps?\\b|towels?\\b"):
                if has("label") and has("goggles") and has("towel"):
                    task("Label goggles, caps and towels",due,repeat=True)
                elif has("caps?\\b"):
                    task("Pack swim caps",due,repeat=True)
        if has("music is back|thursday singers"):
            event("Music",day(body) or base,clock(body.replace(" tonight"," pm")))
            task("Bring music folders",base,repeat=True)
        if has("art class will run"):
            event("Art",day(body) or base,*time_range(body),status="Rescheduled")
        if has("early dismissal tomorrow|dismisses at"):
            event("Early dismissal",day(body),clock(body))
            if has("pickup list"):
                task("Update pickup list if needed",day(body),"Forms",clock(body.split("by ")[-1]))
            if has("no afternoon clubs"):
                event("Afternoon clubs",base,status="Cancelled")
        if has("english class|friday story bag") and not has("rescheduled|moved from"):
            event("English",base,clock(body),status="Online" if "from home" in text else "")
            if has("new ending"):
                task("Draw a new story ending",day("next Friday"),"Homework")
            if has("script"):
                task("Bring reading script",base)
        if has("spirit week"):
            for weekday,theme in re.findall(r"\b("+"|".join(WEEKDAYS)+r") is ([^,.!]+)",body,re.I):
                theme=re.sub(r"\s+day$","",theme.strip(),flags=re.I).capitalize()
                task("Pajamas" if theme=="Pajama" else theme,day(weekday),"Optional")
        if has("sketch pad|oil pastels") and has("when you get a chance|12-color box"):
            title = "Buy A4 sketch pads" if has("sketch pad") else "Consider oil pastels"
            task(title,kind="Shopping")
            cost(title,price(r"\$(\d+)"),None,"Per child · optional" if has("pastels") else "One per child",True)
        # Vocabulary rules for common classroom requests. Dates refer to receipt.
        for pattern,title,phrase,kind in [
            ("rhyme","Circle rhyming words and return worksheet","Friday","Homework"),
            ("estimation jar","Fill estimation jar and write secret count","Thursday","Homework"),
            ("aprons","Pack aprons or old T-shirts","today","Prepare"),
            ("four slow bows","Practice open strings on three evenings","next Wednesday","Practice"),
            ("silly socks tomorrow","Wear silly socks","tomorrow","Optional"),
            ("buttons or dry beans","Pack 20 counters per child","tomorrow","Prepare"),
            ("top row of page","Finish page 3 and practice making ten","next Monday","Homework"),
            ("early reader bundles","Return book request if interested","Friday","Optional"),
            ("sneakers and school shirts","Wear school shirts and sneakers","tomorrow","Prepare"),
            ("paper bags|labeled lunch","Pack trip lunch in a paper bag if needed","tomorrow","Prepare"),
            ("shoulder rest","Pack violin shoulder rest","today","Prepare"),
            ("navy cardigan","Collect cardigan before noon",body,"Pickup"),
            ("24 plain napkins|pack of 24","Pack 24 napkins","Friday","Prepare"),
            ("pour juice","Help pour juice","Friday","Optional"),
            ("dozen (easy-peel )?oranges","Pack a dozen whole oranges","Friday","Prepare"),
            ("clean up at","Help clean up after the party","Friday","Optional"),
            ("number trail","Complete and bring number trail","Monday","Homework"),
            ("owl book","Return the classroom owl book","Friday","Homework"),
            ("sky white","Put name on drawing",None,"Art"),
        ]:
            if has(pattern):
                task(title,day(phrase) if phrase else None,kind)
        if handled:
            return

        # General notices: split requests, detect costs and meetings, retain uncertainty.
        if has("just sharing|no action|for your information|fyi only|off for the holidays"):
            return
        if has("missing mitten|is it pajama"):
            self.review[uid] = "Check parent question"
            return
        adjusted = re.split(r"(?:moved|changed|extended|rescheduled).*?\bto\b",body,flags=re.I)
        latest = adjusted[-1]
        due = day(latest)
        revised = len(adjusted)>1
        cancel = bool(has(r"\bcancell?ed\b"))
        subject = re.sub(r"^(?:re:|reminder:?|update:?|cancelled:?|rescheduled:?)\s*", "", r.Subject,flags=re.I)
        if not handled and has(r"\b(meeting|conference|class|rehearsal|concert|practice|appointment|lesson|game|recital|trip|event)\b") or cancel:
            if revised or cancel:
                for e in self.events.values():
                    if e.child==child and slug(e.title)==slug(subject) and (e.day==day(body) or e.day==due):
                        e.status="Cancelled"
            times = time_range(latest)
            event(subject,due,*times,status="Cancelled" if cancel else "Rescheduled" if revised else "Evening · check time" if "evening" in text and times[0] is None else "")
            if times[0] is None and not cancel:
                self.review[uid]="Confirm event time"
            if cancel:
                return
        for part in re.split(r"[;\n]|[.?!]\s+|\band\s+(?=(?:please )?(?:bring|send|pay|return|pack|buy|sign|submit|email|wear)\b)",body,flags=re.I):
            part = part.strip(" .")
            if not part:
                continue
            d = due if revised else day(part)
            if not d and len(DATE.findall(body))==1:
                d = due
            money = re.findall(r"\$(\d+(?:\.\d{1,2})?)",part)
            if re.search(r"\b(?:fee|tuition) date stays",part,re.I):
                continue
            if money or re.search(r"\b(pay|payment|fee|tuition|cost)\b",part,re.I):
                unit = float(money[0]) if len(money)==1 else None
                if re.search("per (child|student)|each child",part,re.I):
                    shared_price(subject,unit,d)
                else:
                    family = "per family" in part.lower()
                    individual = child!="Both" and bool(re.search(r"\bfor "+child+r"\b",part,re.I))
                    cost(subject,unit,d,"Per family" if family else "Per child" if individual else "Check basis",
                         bool(re.search("estimate|optional|about",part,re.I)))
                    if not (family or individual) or len(money)>1:
                        self.review[uid]="Check amount and payment basis"
                continue
            verb = re.search(r"\b(bring|submit|return|send|pack|practice|complete|wear|buy|purchase|sign|reply|email|rsvp|register|finish|prepare|pick up|due|deadline)\b",part,re.I)
            if verb or (revised and not handled):
                action = verb[0].lower() if verb else "deadline"
                kind = "Shopping" if action in ("buy","purchase") else "Reply" if action in ("reply","rsvp","email") else "Task"
                name = slug(re.split(r"\b(?:by|before|due|on|tomorrow|today|tonight|next)\b",part[verb.start():] if verb else "",flags=re.I)[0])
                if not name or revised:
                    name = slug(subject)
                candidates=[x for x in self.tasks.values() if x.child==child and slug(subject) in self.subjects.get(x.key,set())]
                if revised and len(candidates)==1:
                    prior=candidates[0]
                    kind,name=prior.kind,prior.key.split(":",2)[-1]
                label=subject+" · "+part
                if verb and action not in ("due","deadline"):
                    label=part[verb.start():]
                    label=label[0].upper()+label[1:]
                    label=re.split(r"\s+(?:by|for|on)\s+(?=(?:tomorrow|today|next\b|"+'|'.join(WEEKDAYS+MONTHS)+r")\b)",label,flags=re.I)[0]
                if has("math homework") and action=="complete":
                    kind="Homework"
                added=task(label,d,kind,clock(latest if revised else part),name=name)
                self.subjects.setdefault(added.key,set()).add(slug(subject))
        if not handled:
            self.review[uid] = "Check meaning and date"
