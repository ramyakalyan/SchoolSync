"""Create the reproducible Family Demo inbox, leaving all existing files alone."""
import csv
from datetime import datetime
from pathlib import Path
from generate_data import COLUMNS, SOURCES

OUTPUT = Path(__file__).resolve().parent / "Data" / "SchoolSync_Demo.csv"

# Day | time | source | child | attachment | sender | subject | message
MESSAGES = """
07|07:12|N|Both|PDF|Larkfern Grove Elementary|The Grove Gazette|Just sharing a little good news. Our first graders filled the kindness tree with 86 paper leaves last week. The photo on page two is my favorite.
07|09:08|E|AB|None|Ms. Nessa Bellwyn|Reading folder|Please return AB's reading folder by Friday, Dec 11. I'd love to see the three words she picked out at home.
07|13:25|P|Both|Paper form|Larkfern Grade One|Field trip forms|Please sign one permission slip per child by Tuesday, Dec 15. The two green forms are tucked inside the blue folders.
07|16:06|L|Both|PDF|Acorn Abacus Club|December math tuition|December tuition is $32 per child, due Friday, Dec 11. You can use one transfer for siblings.
07|18:14|W|PB|Image|Mr. Oren Mossby|A proud moment|Just sharing a photo of PB reading to her buddy today. She even did different voices for the owls!

08|08:11|E|Both|PDF|Larkfern Media Loft|Library books|Please return both library books by Monday, Dec 14. AB has The Blueberry Moon and PB has A Kite for Pip.
08|10:42|P|Both|PDF|Larkfern Science Circle|Science fair registration|Submit the science fair registration by Tuesday, Dec 15 at 4 pm. One online form covers both sisters.
08|12:28|F|Both|Paper flyer|Larkfern Arts Council|School art competition|Submit one drawing per child for the school art competition by Wednesday, Dec 16 at 3 pm. Write each artist's name on the back.
08|15:50|W|AB|None|Ms. Nessa Bellwyn|Collage afternoon|Bring an old magazine for our collage table today. Torn pages are fine!
08|19:03|L|Both|None|Peachpine Art Room|Drawing kit|Pack crayons and a drawing pad for each child for Tuesday, Dec 15. We have plenty of glue sticks here.

09|07:32|S|PB|None|Larkfern Lunchroom|Lunch account|PB's lunch balance is low. Please pay $9.50 for PB by Friday, Dec 18 to cover the last lunches before break.
09|09:19|E|Both|PDF|Larkfern Science Circle|Science fair registration fee|The registration fee is $14 per family, due Wednesday, Dec 16. Siblings share a display table.
09|14:54|F|PB|Paper invitation|Kit's family|Kit's birthday party|PB, join us at Pebbleplum Play Barn on Saturday, Dec 19 from 10 am to 12 pm for Kit's seventh birthday. RSVP by Tuesday, Dec 15 and mention any allergies.
09|16:01|S|Both|None|Hushwillow Strings|Violin room|Today's violin lesson is in the upstairs studio at 5 pm. The downstairs floor is being waxed.
09|18:37|L|AB|Audio|Hushwillow Strings|Bow practice|Practice violin for 15 minutes before Wednesday, Dec 16. AB can play the first four bars slowly with the recording.

10|08:14|P|Both|None|Larkfern Office|Early dismissal|Early dismissal is Friday, Dec 18 at 12:20 pm. Please pick up both girls at the west gate at 12:20 pm. There is no afternoon bus.
10|10:26|E|Both|PDF|Larkfern Stage Team|Holiday performance|Our school holiday performance is Thursday, Dec 17 from 6 pm to 6:45 pm at the Firefly Hall. Please prepare white shirts and dark trousers for both girls by Thursday, Dec 17.
10|12:05|W|Both|None|Lumi, room parent|Teacher appreciation|Optional teacher appreciation contribution of $5 per family by Wednesday, Dec 16. A handwritten thank-you is just as welcome.
10|15:12|S|Both|None|Cloudbell Music School|Thursday update|Music class is cancelled on Thursday, Dec 17 so the children can attend the school performance. See you after break!
10|19:42|W|PB|Audio|Hushwillow Strings|PB's rhythm|Practice violin for 15 minutes before Wednesday, Dec 16. PB can clap the rhythm once before picking up her bow.

11|07:41|P|Both|None|Larkfern Office|Pajama day|Monday is pajama day! Participation is optional. Please keep slippers at home and wear regular shoes.
11|09:14|E|Both|None|Larkfern Grade One|Orchard visit|Our field trip to Buttonberry Orchard is Wednesday, Dec 16 from 9 am to 1 pm. We'll be back for regular dismissal.
11|11:06|W|AB|None|Lumi, room parent|Friday celebration|Could AB bring 20 paper napkins for the classroom celebration on Friday, Dec 18? Plain ones are perfect.
11|12:39|W|PB|None|Jori, room parent|Party supplies|Please have PB bring 20 small paper plates on Friday, Dec 18 for our classroom celebration. Thanks for helping!
11|15:35|L|Both|None|Quillnest English|Friday readers|Just sharing the list of stories we enjoyed in English today. There is no assignment over the weekend.

12|08:28|S|Both|None|Minnowmint Swim Club|Next Saturday|The swimming lesson on Saturday, Dec 19 is from 9 am to 9:45 am in the shallow pool.
12|10:16|L|Both|None|Minnowmint Swim Club|Pool bag|Pack goggles and a towel for each swimmer for Saturday, Dec 19. The changing rooms have reopened.
12|11:58|P|Both|None|Larkfern Science Circle|Science fair registration|We've extended the science fair registration deadline from Tuesday, Dec 15 to Thursday, Dec 17 at 4 pm. The fee date stays the same.
12|14:21|W|Both|None|Lumi, room parent|Library reminder|Quick reminder to return both library books on Monday, Dec 14. The book cart leaves right after attendance!
12|17:25|E|Both|None|Acorn Abacus Club|December math tuition|Reminder about December tuition. If you've already paid for both girls, you can ignore this email.

13|08:25|L|AB|PDF|Acorn Abacus Club|Math homework|Complete the math homework on page 6 by tomorrow. AB only needs to do the four number bonds at the top.
13|09:06|L|PB|PDF|Acorn Abacus Club|Math homework|Please complete the math homework on page 7 by tomorrow. PB can use coins to solve the two word problems.
13|10:48|S|Both|None|Minnowmint Swim Club|Lane change|Swimming has been rescheduled from Saturday, Dec 19 at 9 am to Saturday, Dec 19 from 10:30 am to 11:15 am. The pool is hosting a junior meet.
13|13:17|P|Both|None|Larkfern Grade One|Celebration helpers|Please pack two labeled water bottles for Friday, Dec 18 and bring 12 sealed snack bags for our classroom celebration on Friday, Dec 18.
13|17:02|W|Both|None|Peachpine Art Room|Extra supplies|If you're out shopping, please buy a soft eraser for each girl by Tuesday, Dec 15. Any brand is fine.
"""


def rows():
    result = []
    for line in MESSAGES.splitlines():
        if not line.strip():
            continue
        day, time, channel, child, attachment, sender, subject, body = line.split("|")
        stamp = datetime.strptime(f"2026-12-{day} {time}", "%Y-%m-%d %H:%M")
        result.append([f"DEMO-{len(result)+1:03}", stamp.date().isoformat(), time,
                       SOURCES[channel], sender, subject, body, child, attachment])
    if len(result)!=35 or any(r[7] not in ("AB","PB","Both") or not all(r) for r in result):
        raise ValueError("Check the demo messages")
    return [COLUMNS,*result]


if __name__=="__main__":
    data=rows()
    if not OUTPUT.exists():
        with OUTPUT.open("x",encoding="utf-8-sig",newline="") as f:
            csv.writer(f).writerows(data)
    with OUTPUT.open(encoding="utf-8-sig",newline="") as f:
        if list(csv.reader(f))!=data:
            raise ValueError("Existing demo differs. It was left untouched.")
    print("Verified",len(data)-1,"notices in",OUTPUT)
