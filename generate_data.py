"""Generate the fictional SchoolSync inbox using only Python's standard library."""

import csv
from collections import Counter
from datetime import date, time
from pathlib import Path

OUTPUT = Path(__file__).resolve().parent / "Data" / "SchoolSync_AB_PB.csv"
COLUMNS = [
    "Communication_ID", "Date_Received", "Time_Received", "Source", "Sender",
    "Subject", "Message", "Child_Name", "Attachment_Type",
]

# Short channel names are expanded before writing the CSV.
SOURCES = {
    "E": "Email", "W": "WhatsApp", "N": "School newsletter",
    "P": "ParentSquare", "F": "Printed flyer", "S": "SMS",
    "L": "Extracurricular learning portals",
}

# December day, time, channel, child, attachment, sender, subject, message.
# AB is in Ms. Vale's 1V and PB is in Mr. Finch's 1F at Cloverwick Elementary.
INBOX = """
01|06:55|N|Both|PDF|Cloverwick Elementary|The Cloverwick Post, December edition|Welcome to December! First graders will visit the Ripplebrook Discovery Hall on Thursday, December 10. Look for a blue permission slip in each child's folder today. Friday the 4th is Silly Socks Day, and our library could use a few grown-ups to help sort the winter book swap that afternoon. If you're working during school hours, there's also a box of bookmarks to cut out at home. Looking ahead, our family science fair is Wednesday evening, December 16. The last day before winter break is Friday the 18th, with buses leaving at 12:15 instead of 3:10. Aftercare will send its own hours separately.
01|08:12|P|AB|None|Ms. Lila Vale|A little reading detective work|AB spotted the word "snow" three times in our poem yesterday. Tonight, could she circle the words that rhyme with it on the yellow sheet? Please tuck it back into her folder by Friday.
01|12:36|E|PB|PDF|Mr. Theo Finch|PB's turn with the estimation jar|PB volunteered to fill our clear jar for Thursday morning. Count out between 20 and 50 small things together, write the number on a folded note and keep it secret! I've attached the little recording sheet.
01|15:10|F|Both|Paper form|Cloverwick Grade 1 Team|Ripplebrook Discovery Hall trip|Thursday, Dec 10, 9:00 am to 2:00 pm. Return a signed slip and $8 admission per student by Friday, Dec 4. Check the school lunch box if your child needs a sack lunch. One form per child, please.
01|16:02|W|Both|None|Nina, Little Lantern Art|Aprons|Paint day today! Old T-shirts are fine if you left the aprons at home 😊

02|07:22|S|Both|None|Willow Note Studio|Violin room|Today's 5 pm beginner violin group meets upstairs in Room 6. The elevator is by the side door.
02|10:04|E|AB|PDF|Ms. Lila Vale|AB's science fair idea|AB wants to find out which paper towel holds the most water. Two brands will do. Could you help her draw the setup and send the question page back on Monday, Dec 7? Save the drawings for her display.
02|15:18|F|PB|Paper invitation|Mira's family|Mira is turning seven!|PB, come paint a tiny flowerpot with us at Fern Loft on Saturday, Dec 12 from 10 to noon. Please text Jo by Dec 6 about allergies and whether you can come. We have a seat saved just for you!
02|18:46|L|AB|Audio|Ivy at Willow Note|The first four bars|AB found a lovely steady beat today. Try four slow bows on the open A string before playing along with the clip. Five minutes on three evenings before next Wednesday is plenty.

03|07:40|P|Both|PDF|Cloverwick Office|Blue slips for the museum|A few folders went home without the blue form on Tuesday. Here's another copy. Please return one signed page and $8 for each first grader by tomorrow for the Dec 10 trip.
03|11:25|E|PB|None|Mr. Theo Finch|What melts ice faster?|PB chose the ice cube experiment for the fair. Have her draw what she thinks will happen with salt and without it. Please send the prediction in by Dec 7. A photo of the two plates would be lovely for her board.
03|14:52|L|Both|None|Juniper Song Club|Thursday singers|We'll start at 5:30 as usual today. Bring a water bottle and the green lyric folder. We're learning the echo part of Winter Window, so nobody needs to read the whole page yet.
03|20:11|W|Both|None|Dee, Grade 1 chat|Socks|Anyone else just remember silly socks tomorrow? Mismatched counts, I checked 😂

04|07:05|P|Both|None|Cloverwick Office|More time for trip forms|We've moved the permission slip and admission deadline from today to Monday, Dec 7 at 3 pm. The museum gave us an extra day to confirm numbers. If you already sent everything, you're all set.
04|12:08|E|AB|None|Ms. Lila Vale|A time to talk about reading|Would Tuesday, Dec 8 at 4:30 pm work for a 15-minute video conference about AB's reading? I can send a link to your work email if that's easier. Please let me know by Monday morning.
04|15:35|L|PB|PDF|Story Sprout English|Friday story bag|PB picked The Red Kite for tonight's 5 pm group. Please bring the book. After class she can draw a new ending on the attached page and bring it next Friday.
04|19:13|S|Both|None|Pebblefin Swim School|Saturday gear|For tomorrow's 10 am lesson each swimmer needs goggles, a cap and a towel. Please label everything. We have kickboards here.

05|08:32|W|PB|None|Jo, Mira's mom|Saturday party|Hi! Did PB get Mira's invite? Let me know by tomorrow if she can make it on the 12th 💛
05|11:16|S|AB|None|Coach Remy|Goggles|AB's goggles kept leaking today. Could you bring a smaller pair next Saturday? Happy to check the fit before class.
05|13:50|E|Both|PDF|Pebblefin Accounts|December swim statement|December tuition is $46 per swimmer, due Dec 11. The annual pool access fee of $15 is charged once per family, even when siblings swim in different lanes. Both names appear on the attached statement.
05|17:24|W|AB|Image|Tess, 1V room parent|Missing mitten|Is this AB's? Found it in the book swap bin yesterday. There's a tiny A inside.

06|09:06|L|Both|None|Number Nest Math|Monday's counters|We're building groups of ten tomorrow at 5. Each child should bring a little bag of 20 buttons or dry beans. Please leave the glass marbles at home this time.
06|12:19|E|PB|None|Mr. Theo Finch|PB's December check-in|I have a video conference opening Tuesday, Dec 8 at 4:30 pm for PB. I'd love to show you her writing samples. Can one of you join for 15 minutes? Please reply tonight if you can.
06|16:28|P|Both|None|Cloverwick Grade 1 Team|Last call for Ripplebrook|Trip forms and admission money are due tomorrow by 3 pm. Please put each child's slip and payment in a separate envelope with their classroom on the front.
06|20:03|W|Both|None|Nina, Little Lantern Art|Sketch pads|We're almost out of paper here. Can you pick up an A4 sketch pad for each of the girls when you get a chance?

07|06:50|N|Both|PDF|Cloverwick Elementary|Cloverwick Post, week of Dec 7|Thursday is museum day! First grade will board buses at 9 sharp. Children bringing lunch from home should pack it in a disposable bag. Our winter coat collection ends Friday, Dec 11, and the lobby racks are already filling up. Thank you to the families who sorted sizes on Saturday. Next week we'll turn the gym into a science gallery. We still need two adults to help set out tables at 4 pm on Wednesday the 16th. Reply to the office if you can leave work early that day. The choir will record its winter songs during school hours on Thursday the 17th. Families will get a private viewing link before break.
07|09:17|P|AB|None|Ms. Lila Vale|Tuesday conference confirmed|Thanks for confirming AB's 4:30 video call tomorrow. The link is in your class calendar. I'll have her reading notebook with me.
07|10:42|E|PB|None|Mr. Theo Finch|See you Tuesday|I've reserved tomorrow's 4:30 video slot for PB. Use the conference button on the 1F page. If you're both at work, you can join from separate devices.
07|15:15|F|Both|Paper flyer|Little Lantern Art|Draw our winter postcard|First-grade artists, show us winter through your window! Bring one original drawing per artist to the studio by Tuesday, Dec 15 at 6 pm. Put your name and age on the back. Winners will be printed on our January postcards.
07|18:20|L|AB|PDF|Number Nest Math|Making ten|AB enjoyed the button game today. Could she finish just the top row of page 3 and show me two ways to make ten at our next Monday session?

08|07:31|S|Both|None|Little Lantern Art|Later start today|Nina is stuck at an appointment. Today's art class will run 5:45 to 6:30 pm instead of 5 to 5:45. Pickup is at the front entrance.
08|11:10|P|PB|Image|Mr. Theo Finch|A peek at our morning|PB read the directions for our class game out loud today. She was so proud when everyone got started on the first try! Just sharing a photo for you to enjoy.
08|15:12|F|AB|Paper form|Cloverwick Library|A book for winter break|AB has been asking about our early reader bundles. If she'd like to take one home, circle two favorite topics and return this slip to the library by Friday, Dec 11.
08|19:02|W|PB|Image|Nina, Little Lantern Art|Oil pastels|PB loved these today. If you buy a set for her postcard, the small 12-color box is $6 at the studio. No need for the big one!

09|07:08|P|Both|None|Cloverwick Office|Tomorrow's field trip|Sneakers and school shirts tomorrow, please. Send a labeled lunch if you didn't order one. We'll be back before regular dismissal. Chaperones should check in at the office at 8:35.
09|12:34|E|PB|None|Ivy at Willow Note|PB's violin|Please bring PB's shoulder rest to our 5 pm instrument lesson today. I think the feet need adjusting. I'll take a look before we tune up.
09|16:21|W|Both|None|Dee, Grade 1 chat|Lunch bags|Just asked the office. Paper bags for the trip tomorrow, no lunch boxes!
09|18:14|L|Both|Audio|Willow Note Studio|Our last rehearsal before break|AB can practice the opening line while PB taps the beat, then switch. Try it twice with the recording. Next Wednesday's violin lesson is still at 5 pm, and parents can come in for the last ten minutes.

10|08:14|S|Both|None|Juniper Song Club|Music cancelled|Our Thursday music class is cancelled today because the rehearsal room has a plumbing leak. Please skip the drive over. We'll credit your account.
10|14:06|P|Both|Image|Cloverwick Grade 1 Team|Back from Ripplebrook|Both buses are back and everyone is in class. The wind tunnel was the clear favorite. Enjoy this photo of our paper parachutes!
10|15:17|F|PB|Paper flyer|Cloverwick Office|Does this belong to PB?|A navy cardigan with PB on the tag is in the office. Please stop by before noon on Dec 18. Unclaimed clothing will go to the winter coat drive.
10|19:39|E|AB|None|Ms. Lila Vale|AB's display board|AB's sketch made me smile. Please help her put the wet towel results on the left and her conclusion on the right. She can dictate the words to you. Send the finished board in on Tuesday, Dec 15.

11|07:16|S|Both|None|Pebblefin Accounts|Swim tuition|December payments are due today. Please use the family account to pay for both swimmers. Ignore this text if your transfer is already pending.
11|10:26|E|PB|PDF|Mr. Theo Finch|PB's science table|Could PB stick her ice photos in order on a piece of cardboard and label the plates? Please send it Tuesday, Dec 15. I've attached a few sample labels in case she wants to trace them.
11|13:40|L|Both|None|Story Sprout English|Friday group online|The library meeting room is being painted. Join today's 5 pm English class through the usual portal from home. Have a pencil nearby and hold up your story drawings when we call your name.
11|18:07|W|AB|None|Coach Remy|Quick fitting|Can AB come at 9:50 tomorrow? Gives us a few minutes to try those goggles before the 10 o'clock group.

12|08:18|S|PB|None|Pebblefin Swim School|Absence recorded|PB is marked absent for today's 10 am swim class. One makeup credit is now in her account. AB is still on the roster.
12|12:29|W|PB|Image|Jo, Mira's mom|Party pics|PB left her flowerpot here to dry! I'll bring it to school Monday. So glad she came 🌷
12|14:05|E|AB|None|Tess, 1V room parent|Friday's winter breakfast|AB signed up for napkins for our Dec 18 breakfast. Could you send 24 plain napkins with her that morning? We could also use someone to help pour juice from 8:30 to 9 if your work schedule allows.
12|17:38|L|PB|None|Number Nest Math|A game for PB|PB is ready for the next number trail. Roll a die, count back from 20 and mark each landing spot. Bring the trail to math on Monday. It's fine if she doesn't get all the way to zero.

13|09:21|W|Both|None|Dee, Grade 1 chat|Spirit week|Is it pajama day tomorrow? Found the note under a car seat 🙈
13|10:15|P|Both|Image|Cloverwick Student Council|Spirit week starts tomorrow|Monday is pajama day! Wear shoes you can run in. Tuesday is favorite color day, Wednesday is crazy hair, Thursday is school colors and Friday is cozy sweater day. Participation is optional.
13|14:47|E|PB|None|Rina, 1F room parent|Fruit for the 1F celebration|Thanks for offering to help! Could PB bring a dozen easy-peel oranges on Friday morning for our 9 am holiday party? Please leave them whole. If you can help clean up at 10, just text me.
13|19:22|L|Both|PDF|Little Lantern Art|Postcard entries|A quick reminder that winter postcard entries close Tuesday at 6 pm. Bring the drawings to class with each artist's name and age on the back. The attached sheet shows the size we can print.

14|06:48|N|Both|PDF|Cloverwick Elementary|The Cloverwick Post, before we break|It's a busy last week! Our science fair opens Wednesday, Dec 16 at 5 pm in the gym. Please have young scientists at their tables by 4:50. Families can wander until 6:30, and boards go home with you that evening. On Thursday, the library will be open until 4 for anyone who wants to borrow a few more books. Friday morning is reserved for classroom celebrations. We'll dismiss at 12:15 pm on Friday, Dec 18, and the building will be closed for winter break from Monday, Dec 21 through Friday, Jan 1. Classes resume Monday, Jan 4. Please check the lost and found near the office before you head out. We have enough single mittens to outfit a small orchestra!
14|08:35|P|AB|None|Ms. Lila Vale|A spot by the windows|AB will be at table 6 on Wednesday. Please send her paper towel board tomorrow morning. She can bring a dry sample of each towel, but let's leave the water at home.
14|12:12|E|Both|PDF|Cloverwick Aftercare|Care after early dismissal|On Friday we'll open at 12:15 and close at 4 pm. To reserve places, list both children on the attached form and return it by Wednesday at noon. The extended session costs $18 per family. Pack a lunch for each child staying with us.
14|15:11|F|PB|Paper note|Mr. Theo Finch|A speaking part for PB|PB offered to welcome visitors to the science fair at 5 pm Wednesday. Please practice this line together tonight, "Welcome to Cloverwick! Come see what we discovered." She'll join her project at table 9 afterward.
14|18:06|L|Both|None|Number Nest Math|That's a wrap for December|The girls made it all the way around our number trail today. We're off for the holidays starting next Monday. All practice games will stay open over break if anyone feels like playing.

15|07:44|S|Both|None|Little Lantern Art|Contest extension|We've extended the postcard deadline from today to Thursday, Dec 17 at 6 pm. You can still hand entries to Nina at today's 5 pm art class.
15|11:18|P|PB|None|Mr. Theo Finch|One small favor for tomorrow|PB's board arrived safely. Could she bring the two empty dishes from her experiment for the fair tomorrow? Plastic would be best. I'll keep them in the classroom until setup.
15|16:09|W|AB|None|Nina, Little Lantern Art|AB's drawing|AB can leave the sky white if she likes! Please pop her first name on the back before she hands it in.
15|20:12|E|Both|None|Ivy at Willow Note|Tomorrow's lesson and the school fair|Several Cloverwick families mentioned the science fair. Our Wednesday violin group will still meet from 5 to 5:45, but I can offer a makeup on Saturday, Dec 19 at 11:30. Please email by 10 tomorrow morning if you'd like me to hold two spots.

16|07:20|P|Both|PDF|Cloverwick Office|Science fair tonight|Doors open for presenters at 4:40 pm. Please use the gym entrance and check in by 4:50. Visitors are welcome from 5 to 6:30. The attached map shows where to park while the back lot is closed.
16|09:08|S|Both|None|Cloverwick Aftercare|Friday registration|Still need care after Friday's early release? Send us your form by noon today. Pickup is by 4 pm.
16|12:34|E|AB|None|Ms. Lila Vale|AB's library bundle|The animal books AB chose are in her backpack. The tiny owl book belongs to the classroom, so please return that one on Friday. The others can stay home until January.
16|18:56|W|PB|Image|Rina, 1F room parent|Our greeter|PB absolutely nailed that welcome! Got a nice pic in case you were over at AB's table.

17|07:03|L|Both|None|Juniper Song Club|Music is back on|The room is dry and we're back at 5:30 tonight. Please bring the green folders. Parents can come in at 6 to hear our last song. Last week's credit is on your January statement.
17|10:33|P|Both|None|Cloverwick Office|Tomorrow's pickup plan|Early dismissal tomorrow at 12:15 pm. If the girls are going home with someone different, please update the pickup list for each child by 9 am. Bus riders will arrive about three hours earlier than usual.
17|15:16|F|AB|Paper note|Ms. Lila Vale|Breakfast tomorrow|Just a reminder that AB is our napkin helper. Please send the pack of 24 tomorrow morning. Cozy sweaters are welcome, especially the silly ones!
17|19:47|W|PB|None|Rina, 1F room parent|Oranges|Still good for the dozen oranges tomorrow? Drop them at the door if you've got an early meeting.

18|06:58|S|Both|None|Cloverwick Office|Early release today|Cloverwick dismisses at 12:15 today. No afternoon clubs. Registered aftercare families should use the west door for pickup.
18|09:27|L|AB|PDF|Story Sprout English|AB's Friday reading part|AB is reading the little fox's lines at our 5 pm English class today. Her lines are highlighted on page 2. Bring the script or read from our classroom copy.
18|12:42|E|PB|Image|Mr. Theo Finch|A holiday hello from 1F|PB made a second card for our bus driver so nobody would be left out. I thought you'd enjoy seeing her drawing. Have a restful break, and thank you for the oranges!
18|17:54|W|Both|None|Coach Remy|Pool tomorrow|Heads up, tomorrow's swim lesson starts at 9 instead of 10 because of the holiday meet. Same lanes. Don't forget caps!
"""


def build_rows():
    rows = []
    for line in INBOX.splitlines():
        if not line.strip():
            continue
        day, clock, channel, child, attachment, sender, subject, message = line.split("|")
        received = date(2026, 12, int(day))
        rows.append([
            f"SS-{len(rows) + 1:03d}", received.isoformat(), clock,
            SOURCES[channel], sender, subject, message, child, attachment,
        ])
    return rows


def validate(rows):
    if len(rows) != 75 or len({row[0] for row in rows}) != 75:
        raise ValueError("Expected 75 records with unique IDs.")
    previous = None
    for row in rows:
        if len(row) != len(COLUMNS) or not all(field.strip() for field in row):
            raise ValueError(f"Incomplete record: {row}")
        day = date.fromisoformat(row[1])
        stamp = (day, time.fromisoformat(row[2]))
        if not date(2026, 12, 1) <= day <= date(2026, 12, 18):
            raise ValueError(f"Date out of range in {row[0]}")
        if previous and stamp < previous:
            raise ValueError(f"Out of order: {row[0]}")
        previous = stamp
    if {row[3] for row in rows} != set(SOURCES.values()):
        raise ValueError("Unexpected or missing source.")
    if {row[7] for row in rows} != {"AB", "PB", "Both"}:
        raise ValueError("Unexpected or missing child name.")


def main():
    rows = build_rows()
    validate(rows)
    # Exclusive creation protects any existing file, including manual edits.
    if not OUTPUT.exists():
        with OUTPUT.open("x", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(COLUMNS)
            writer.writerows(rows)

    with OUTPUT.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        header = next(reader, None)
        saved = list(reader)
    if header != COLUMNS or saved != rows:
        raise ValueError(f"{OUTPUT} differs from the generated data. Left it unchanged.")
    validate(saved)
    print("Validated", len(saved), "records in", OUTPUT)
    print("Columns:", ", ".join(header))
    for column in ("Source", "Child_Name"):
        index = header.index(column)
        print(column, dict(Counter(row[index] for row in saved)))


if __name__ == "__main__":
    main()
