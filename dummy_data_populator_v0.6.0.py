# requires: psycopg, pwdlib[argon2]
# populates existing postgres DB with dummy data
    # does NOT populate tables for: authentication and verification data, scraped data

# run command: python <this_script_name> <DSN> --reset
    #DSN format: postgresql://[user[:password]@][netloc][:port][/dbname][?param1=value1&...]


import argparse

import os
import random
import sys
from datetime import UTC, datetime, timedelta
from typing import LiteralString

import psycopg

# from psycopg.rows import TupleRow
from psycopg.types.json import Jsonb
from pwdlib import PasswordHash

#=================================Static Values=================================

#seed = random.Random(67) #not used for now, we want some randomness

# same password for all dummy accounts
dummy_password = "Password_123"
#only hashing once and using this result for efficiency
hasher = PasswordHash.recommended()
password_hash = hasher.hash(dummy_password) 

#script creates this many admin users and this many student users
user_count = 20

now = datetime.now(UTC)

anon_username_fields = ["student","campus","uni","college","whistleblower","reviewer","critic"]

#==================================================================


#wipes any existing data from all tables for a fresh re-population
def erase_data(cur: psycopg.Cursor) -> None:
    cur.execute("""
        TRUNCATE Schools, Users, Departments, Locations, Events, Dining, 
        Courses, Sessions, Enrolments, Offerings, Students, Deadlines, Instructors, 
        Reviews_generic, Review_votes, Review_replies, Reviews_educational, 
        Reviews_dining, Dining_items, Reviews_resources, Authentications, Notifications,
        Groups, Memberships, Registrations, Event_responses, Scraped_information, 
        Attendance, Event_embeddings
        RESTART IDENTITY CASCADE""")


# runs an insert operation and returns the serials created
def insert(cur: psycopg.Cursor, query: LiteralString, params:tuple) -> int | str:
    cur.execute(query, params)
    return cur.fetchone()[0] # type: ignore

#inserts dummy data into all tables
def insert_all(cur: psycopg.Cursor):  # noqa: C901 - done since this is a dev script that just inserts data into many tables
    
    school_ids = []
    for i in range(min(10, user_count)):
        school_id = insert(cur, "INSERT INTO Schools (school_name) VALUES (%s) RETURNING school_id",
        (f"{random.choice(('University', 'College'))} of Test {i+1}",)
        )
        school_ids.append(school_id)


    department_ids = []
    i = 1
    for school_id in school_ids:
        dept_id = insert(cur, "INSERT INTO Departments (school_id, " 
        "department_name, department_code) "
        "VALUES (%s, %s, %s) RETURNING department_id", (school_id, 
        f"Test {random.choice(('Department', 'School'))} {i}", f"TEST{i}")
        )
        i+=1
        department_ids.append((dept_id, school_id))


    location_ids = []
    for school_id in school_ids:
        location_id = insert(cur, "INSERT INTO LOCATIONS (school_id, address_street, "
        "address_room, city, state_code, zipcode, on_campus, location_status, "
        "open_hours) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING location_id",
        (school_id, 
        f"{random.randint(1,5000)} Test {random.choice(('St','Rd','Ln','Circle','Dr'))}",
        f"{random.choice(('room','Rm','suite'))} {random.randint(1,400)}", 
        f"Test City {random.randint(1,10)}", random.choice(("TX","KS","OK","CA","NY")), 
        f"{random.randint(0, 99999):05d}", True, "active",
        Jsonb([{'days': [0,6], 'times': []}, {'days': [1,2,3,4,5], 'times': [['09:00', '17:00']]}]))
        )
        location_ids.append((location_id, school_id))
        #update locations for schools
        cur.execute("UPDATE Schools SET location_id = %s WHERE school_id = %s", 
                    (location_id, school_id))

    usernames = []

    for i in range(user_count):
        admin_username = f"test_admin{i}"
        insert(cur, "INSERT INTO Users (username, account_type, hashed_password) "
        "VALUES (%s,%s,%s) RETURNING username", (admin_username,"admin",password_hash))
        usernames.append(admin_username)

    student_ids = []
    usernames_by_student = {}
    for i in range(user_count):
        username = f"test_student{i}"
        insert(cur,"INSERT INTO Users (username, account_type, hashed_password) VALUES "
        "(%s,%s,%s) RETURNING username", (username, "student", password_hash))
        
        student_id = insert(cur, "INSERT INTO Students (username, first_name, last_names, dob, "
        "edu_email, zipcode, account_status, created_at, interests) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING student_id", (username, 
        f"TestFirstName{i}", f"Test last Names{i}", datetime(random.randint(1970,2009),
        random.randint(1,12), random.randint(1,28), tzinfo=UTC).date(),
        f"test_edu_email-{username}@test.edu", f"{random.randint(0, 99999):05d}", 
        random.choice(["pending", "open", "denied", "closed"]), 
        now - timedelta(days=i+random.randint(1,10)), 
        random.choice((["coding", "software", "history"], ["research", 
        "geography", "music"], ["travelling", "art", "languages"]))))
        student_ids.append(student_id)
        usernames_by_student[student_id] = username
        usernames.append(username)



    session_ids = []
    for school_id in school_ids:
        session_id = insert(cur, "INSERT INTO Sessions (school_id, session_name, academic_year, "
        "session_start, session_end) VALUES (%s,%s,%s,%s,%s) RETURNING session_id",
        (school_id, "Fall 2026", 2026, "2026-08-17", "2026-12-03"))
        
        session_ids.append((session_id, school_id))


    
    course_ids = []
    for (dept_id, school_id) in department_ids:
        course_id = insert(cur, "INSERT INTO Courses (department_id, course_code, course_number, "
        "course_name, course_description, course_credits) "
        "VALUES (%s,%s,%s,%s,%s,%s) RETURNING course_id",
        (dept_id, "TEST", f"{random.randint(100,999)}{random.choice(('','AN','AQ','K'))}",
        f"Test Course from {dept_id}", "Test course description.", 3.0))
        course_ids.append((course_id, dept_id, school_id))

    
    session_by_school = {school_id: session_id for session_id, school_id in session_ids}
    location_by_school = {school_id: location_id for location_id, school_id in location_ids}
    students_by_school = {school_id: [] for school_id in school_ids}
    
    #to assign students to schools randomly 
    # but also preserve the order of students being added
    students_randomised = random.sample(student_ids, len(student_ids))

    enrolments = []
    for index, student_id in enumerate(students_randomised):
        #enrolled_school = random.choice(school_ids)
        enrolled_school = school_ids[index % len(school_ids)]
        students_by_school[enrolled_school].append(student_id) 
        
        session = session_by_school[enrolled_school]
        enrolment_id = insert(cur, """INSERT INTO Enrolments (student_id, school_id, 
                           majors, minors, is_primary, degree_seeking, first_semester)
                           VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING enrolment_id""",
                           (student_id, enrolled_school, 
                            random.choice((None, ["BS Computer Science"], 
                            ["BS Biology"], ["BA History","BEng Mechanical Eng"])), 
                           random.choice([None,["Math"],["Math", "CE"]]), 
                           random.choice((True,False)),True,
                           session))
        enrolments.append((enrolment_id, student_id, enrolled_school))

    
    school_by_student = {student_id: school_id for _, student_id, school_id in enrolments}

                
    
    instructor_ids = []
    for dept_id, school_id in department_ids:
        location_id = location_by_school[school_id]
        instructor_id = insert(cur, "INSERT INTO INSTRUCTORS (instructor_fname, "
        "instructor_lnames, instructor_department, instructor_email, instructor_office) "
        "VALUES(%s,%s,%s,%s,%s) RETURNING instructor_id", ("TestFname", "Test last name", dept_id,
        f"test.instructoremail_{dept_id}@testuniversity.edu", location_id))
        instructor_ids.append((instructor_id, dept_id, school_id))


    offering_ids = []
    for course_id, dept_id, school_id in course_ids:
        session_id = session_by_school[school_id]
        location_id = location_by_school[school_id]
        dept_instructors = []
        for instructor_id, department_id, _ in instructor_ids:
            if department_id == dept_id:
                dept_instructors.append(instructor_id)
        offering_id = insert(cur, "INSERT INTO Offerings (course_crn, course_id, location_id, " 
            "offering_session, class_timings, school_id, primary_instructor) " 
            "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING offering_id",
            (f"{course_id+1234}",course_id, location_id, session_id, 
            Jsonb([{'days': [2,4], 'times': [['11:00','12:15']]}, 
                   {'days': [0,1,3,5,6], 'times': []}]), 
            school_id,
            random.choice(dept_instructors)))
        offering_ids.append((offering_id, course_id, dept_id, school_id, session_id))


    dining_locations = []
    for (location_id, school_id) in location_ids:
        dining_id = insert(cur, "INSERT INTO DINING (dining_name, location_id, cuisine, "
        "reservations, event_status) VALUES (%s, %s, %s, %s, %s) RETURNING dining_id", 
        (f"test restaurant {location_id}", location_id, 
        [random.choice(('indian','chinese','korean'))],
        random.choice((True,False)), random.choice((True,False))))
        dining_locations.append((dining_id, school_id, location_id))
    
    
    dining_items = []
    for dining_id, school_id, _location_id in dining_locations:
        # pick a random student from the school for review item added by
        student = random.choice(students_by_school[school_id])
        for i in range(10):
            item_name = f"test food item {i}"
            item_id = insert(cur, "INSERT INTO Dining_items (dining_id, item_name, item_price, "
            "item_calories, item_ingredients, dietary_tags, entered_by) VALUES "
            "(%s,%s,%s,%s,%s,%s,%s) RETURNING item_id", (dining_id, item_name, 
                                                         round(random.uniform(1,25),2),
            random.randint(100,1200),["sugar","spice","everything nice"], [], 
            usernames_by_student[student]))
            dining_items.append((dining_id, item_id, item_name))
        

    #one review per student
    reviews_generic = []
    review_times = {}
    for student_id in student_ids:
        school_id = school_by_student[student_id]
        review_time = now - timedelta(hours=random.randint(1,10))
        
        #splitting reviews into categories
        review_state = random.choice(("excellent", "very good", 
                                      "good", "mediocre", "bad", "very bad"))
        match review_state:
            case "excellent":
                review_title = "Amazing quality!! :D"
                review_comment = "Excellent review!!! This is the best thing on Earth!!!"
                rating = 5.0
            case "very good":
                rating = 4.0
                review_title = "Great service! :)"
                review_comment = "Very good review! Great job!"
            case "good":
                rating = 3.5
                review_title = "Good support"
                review_comment = "Good review. This is pretty good value for money."
            case "mediocre":
                rating = 2.5
                review_title = "Was okay, but could be better :/"
                review_comment = "Mediocre review. Half good, half not so good."
            case "bad":
                rating = 1.5
                review_title = "Not great :("
                review_comment = "Bad review. Lots of things to improve"
            case "very bad":
                rating = 1.0
                review_title = "Horrible :<"
                review_comment = "Very bad review!! Everything sucks, you should go out of business"
        
        #anonymous reviews
        is_anonymous = random.choice([True, False])
        anonymous_username = None
        if is_anonymous:
            anonymous_username = (
            f"{random.choice(anon_username_fields).title()}_"
            f"{random.choice(anon_username_fields).title()}"
            f"{random.randint(0,9)}{random.randint(0,9)}"
            )
        
        review_id = insert(cur, "INSERT INTO Reviews_generic (student_id, school_id, rating, "
        "review_tags, review_title, review_comment, anonymous, anonymous_username, submitted) " 
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING review_id", (student_id, school_id, 
        rating, random.choice((["Helpful","Comprehensive","Most upvoted"],["Good resources"],[])), 
        review_title, 
        review_comment, is_anonymous, anonymous_username, review_time))
        reviews_generic.append((review_id, student_id, school_id))
        review_times[review_id] = review_time


    for review_id, student_id, _school_id in reviews_generic:
        if random.choice((True, False)):
            random_student = random.choice(student_ids)
            #ensure voter is not the review author
            while random_student == student_id:
                random_student = random.choice(student_ids)
            insert(cur, "INSERT INTO Review_votes (review_id, voter_id, is_upvote, "
            "vote_time) VALUES (%s,%s,%s,%s) RETURNING review_id", 
            (review_id, random_student, random.choice((True, False)), 
            review_times[review_id] + timedelta(seconds=random.randint(
                0, int((now - review_times[review_id]).total_seconds())))))



    offerings_by_school = {school_id: [] for school_id in school_ids}
    #offerings_by_student = {student_id: [] for student_id in student_ids}
    dining_by_school = {school_id: [] for school_id in school_ids}
    items_by_dining = {}

    for offering_id, course_id, dept_id, school_id, session_id in offering_ids:
        offerings_by_school[school_id].append(
            (offering_id, course_id, dept_id, session_id)
        )

    for dining_id, school_id, _location_id in dining_locations:
        dining_by_school[school_id].append(dining_id)
        items_by_dining[dining_id] = []

    for dining_id, _item_id, item_name in dining_items:
        items_by_dining[dining_id].append(item_name)



    #TODO: insertions to remaining tables

    #Review_replies
    
    review_replies = []
    for review_id, student_id, _school_id in reviews_generic:
        if random.choice((True, False)):
            
            random_student = random.choice(student_ids)
            #ensure voter is not the review author
            while random_student == student_id:
                random_student = random.choice(student_ids)
            
            reply_type = random.choice(("agree", "disagree", "add-details", "question"))
            match reply_type:
                case "agree":
                    reply_content = "I agree with your review!"
                    #action = "upvote"
                case "disagree":
                    reply_content = "I disagree with your review!"
                    #action = "downvote"
                case "add-details":
                    reply_content = "Adding on more info!"
                case "question":
                    reply_content = "I'm asking a question!"

            is_anonymous = random.choice([True, False])
            anonymous_username = None
            if is_anonymous:
                anonymous_username = (
                f"{random.choice(anon_username_fields).title()}_"
                f"{random.choice(anon_username_fields).title()}"
                f"{random.randint(0,9)}{random.randint(0,9)}"
            )            
            reply_id = insert(cur, "INSERT INTO Review_replies (review_id, "
                              "replier_id, anonymous_reply, anonymous_username, "
                              "reply_content, reply_time) "
                              "VALUES (%s,%s,%s,%s,%s,%s) RETURNING reply_id",
                              (review_id, random_student, is_anonymous, anonymous_username,
                               reply_content, 
                               review_times[review_id]+
                               timedelta(seconds=random.randint(
                                   0, int((now - review_times[review_id]).total_seconds()))
                                   )
                                )
                        )
            review_replies.append((reply_id, review_id, random_student))

    
    #Reviews_educational, Reviews_dining, Reviews_resources
    for i, (review_id, student_id, school_id) in enumerate(reviews_generic):
        if i % 3 == 0:
            offering_id, _course_id, dept_id, _session_id = random.choice(
            offerings_by_school[school_id])
            instructor_id = random.choice([ instructor_id for instructor_id, department_id, 
                                           _school_id in instructor_ids if department_id == dept_id
            ])

            insert(cur, "INSERT INTO Reviews_educational (review_id, student_id, offering_id, "
                   "instructor_id, department_id, class_method, student_tips) "
                   "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING review_id",
                   (review_id, student_id, offering_id, instructor_id, dept_id,
                    "in-person", "start on homework early and go to lectures!"))

        elif i % 3 == 1:
            dining_id = random.choice(dining_by_school[school_id])
            ordered_items = random.sample(items_by_dining[dining_id], random.randint(1,3))
            spent_min = random.randint(5,30)

            insert(cur, "INSERT INTO Reviews_dining (review_id, dining_id, ordered_items, "
                   "diner_count, spent_range, order_method, cleanliness_rating, service_rating, "
                   "spiciness_rating, recommended_food, avoid_food, accommodates_diets) "
                   "VALUES (%s,%s,%s,%s,%s::int4range,%s,%s,%s,%s,%s,%s,%s) RETURNING review_id",
                   (review_id, dining_id, ordered_items, random.randint(1,4),
                    f"[{spent_min},{spent_min+11})",
                    random.choice(("dine-in","drive-through","pickup","delivery",
                                   "other app delivery")), random.randint(2,10)/2,
                                   random.randint(2,10)/2, random.randint(2,10)/2,
                                   ordered_items[:1], [], []))

        else:
            insert(cur, "INSERT INTO Reviews_resources (review_id, resource_type, campus_staff) "
                   "VALUES (%s,%s,%s) RETURNING review_id", (review_id, random.choice((
                       "academic", "campus facilities", "tech support", "parking", "internet/WiFi",
                         "management", "club/org", "fundraising")), ["test staff"]))
    
    
    
    
    #Events
    event_ids = []
    for location_id, school_id in location_ids:
        event_creator = random.choice(usernames)
        event_name = random.choice(("Test club", "Test department", 
                                    "Test school", "Test org")) + " " + random.choice(("Party",
                                    "Social","Game night","Mixer","Hackathon")) 
        event_start = now + timedelta(days=random.randint(1,14))
        event_end = event_start + timedelta(hours=random.randint(1,5))

        event_time = ('{["' + event_start.isoformat()+ '","'+ event_end.isoformat() +'")}')

        event_id = insert(cur,"INSERT INTO Events (event_name, event_time, event_location, "
                          "event_description,event_creator, event_tags, public_cost, student_cost) "
                          "VALUES (%s,%s::tstzmultirange,%s,%s,%s,%s,%s,%s) RETURNING event_id",
                          (event_name, event_time, location_id,
                           "Test campus event", event_creator, ["test", "campus"], 10.00, 0.00))
        event_ids.append((event_id, school_id))
    
    #Event_responses
    for event_id, school_id in event_ids:
        for student_id in students_by_school[school_id]:
            insert(cur, "INSERT INTO Event_responses (username, event_id, response_time, "
                   "user_action) VALUES (%s,%s,%s,%s) RETURNING response_id",
                    (usernames_by_student[student_id], event_id, now, 
                    random.choice(("saved", "dismissed", "opened"))))
    
    #Deadlines
    for student_id in student_ids:
        insert(cur, "INSERT INTO Deadlines (student_id, deadline_action, deadline_datetime, "
               "deadline_description) VALUES (%s,%s,%s,%s) RETURNING deadline_id",
               (student_id, "assignment due", now + timedelta(days=random.randint(1,14)),
                "test assignment deadline"))

    
    #Authentications
    #pending status inserted, then updated to denied/approved so trigger runs as normal
    for student_id in student_ids:
        cur.execute("SELECT account_status, created_at FROM Students WHERE student_id = %s",
                    (student_id,))
        account_status, created_at = cur.fetchone() # pyright: ignore[reportGeneralTypeIssues]
        auth_id = insert(cur, "INSERT INTO Authentications (student_id, status, documents, "
                         "submitted_time) VALUES (%s,%s,%s,%s) RETURNING authentication_id",
            (student_id, "pending",[f"dummy://documents/{student_id}.pdf"], created_at))
        if account_status != "pending":
            if account_status == "denied":
                status = "denied"
            else:
                status = "approved"
            cur.execute("UPDATE Authentications SET status=%s, reviewed_time=%s, admin_message=%s "
                        "WHERE authentication_id = %s",(status, now, "dummy decision", auth_id))
    
    
    
    #Notifications
    for username in usernames:
        sent_time = now - timedelta(hours=random.randint(1,48))
        read_time = None
        if random.choice((True,False)):
            read_time = now - timedelta(seconds=random.randint(1,300))
        insert(cur, "INSERT INTO Notifications (username, notification_title,notification_message, "
               "sent_time, read_time) VALUES (%s,%s,%s,%s,%s) RETURNING notification_id",
               (username, "test notification", "test notification message", sent_time, read_time))

    
    #Groups
    group_ids = []
    for dept_id, school_id in department_ids:
        group_owner = usernames_by_student[students_by_school[school_id][0]]
        group_id = insert(cur, "INSERT INTO Groups (group_name, group_description, group_owner, "
                "is_verified, created_at, school_id, department_id, group_type, "
                 "group_contact, group_links) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
                 "RETURNING group_id", (f"test group {school_id}", "test campus club", group_owner, 
                                        True, (now - timedelta(days=random.randint(5,120))).date(), 
                                        school_id, dept_id, "club",
                                        Jsonb({"email": f"club{school_id}@test.edu"}),
                                        Jsonb({"website": f"test.edu/orgs/{school_id}"})))
        group_ids.append((group_id, school_id, group_owner))



    #Memberships
    for group_id, school_id, group_owner in group_ids:
        for student_id in students_by_school[school_id]:
            username = usernames_by_student[student_id]
            if username == group_owner:
                membership_status = "active"
            else:
                membership_status= random.choice(("active", "pending", "denied", "cancelled"))

            roles = ["member"]
            if username == group_owner:
                roles.append("owner")
            membership_end = None
            if membership_status == "cancelled":
                membership_end = now
            
            insert(cur,"INSERT INTO Memberships (username, group_id, roles, membership_start, " 
            "membership_end, membership_status) VALUES (%s,%s,%s,%s,%s,%s) "
            "RETURNING username", (username, group_id, roles, 
                                        now - timedelta(days=random.randint(1,4)),
            membership_end, membership_status))
        
    
    #Registrations
    registrations = []
    for student_id in student_ids:
        school_id = school_by_student[student_id]
        for offering_id, _course_id, _dept_id, session_id in offerings_by_school[school_id]:
            insert(cur,"INSERT INTO Registrations (student_id, offering_id, study_group, auditing) "
                "VALUES (%s,%s,%s,%s) RETURNING student_id", 
                (student_id,offering_id, random.choice((True,False)),False))
            registrations.append((student_id, offering_id, session_id))

    
    #Attendance

    session_dates = {}
    for session_id, _school_id in session_ids:
        cur.execute("SELECT session_start, session_end FROM Sessions WHERE session_id = %s",
                    (session_id,))
        session_dates[session_id] = cur.fetchone()

    for student_id, offering_id, session_id in registrations:
        session_start, session_end = session_dates[session_id]
        for i in range(14):
            attendance_date = session_start + timedelta(days=i)
            class_day = (attendance_date.weekday() + 1) % 7
            if attendance_date<= min(session_end,now.date()) and class_day in (2,4):
                cur.execute("INSERT INTO Attendance (student_id, offering_id, attendance_date, " \
                "student_present) VALUES (%s,%s,%s,%s)", (student_id, offering_id, attendance_date,
                                                          random.choice((True,True,False))))



# ===== v0.7 additions: more reviews, past terms, extra instructors, appointments, chat =====
PAST_TERMS = [
    ("Spring 2026", 2026, "2026-01-12", "2026-05-08"),
    ("Fall 2025", 2025, "2025-08-18", "2025-12-05"),
    ("Spring 2025", 2025, "2025-01-13", "2025-05-09"),
    ("Fall 2024", 2024, "2024-08-19", "2024-12-06"),
    ("Fall 2022", 2022, "2022-08-15", "2022-12-02"),
]
TAGS = {
    "edu": (
        ["clear lectures", "helpful office hours", "fair grading", "extra credit", "engaging",
         "would take again"],
        ["tough grader", "lots of homework", "exam heavy", "attendance mandatory",
         "hard to reach"],
    ),
    "dining": (
        ["would eat here again", "good value", "fast service", "large portions", "fresh", "clean"],
        ["long wait", "overpriced", "small portions", "bland"],
    ),
    "resource": (
        ["helpful staff", "easy to find", "reliable", "responsive"],
        ["crowded", "outdated", "slow response", "confusing"],
    ),
}
REVIEW_TEXT = {
    "pos": [
        ("Really solid experience", "Would recommend it to other students. It all just worked."),
        ("Great, would go back", "Consistently good. Better than I expected."),
    ],
    "mid": [
        ("It was fine overall", "Some good parts and some not so good. Nothing special."),
        ("Decent but uneven", "Hit or miss depending on the day. Could use improvement."),
    ],
    "neg": [
        ("Would not recommend", "Several problems and little follow-up. Expect frustration."),
        ("Disappointing", "Did not meet expectations and nobody seemed to care."),
    ],
}

DIETS = ["halal", "vegan", "vegetarian", "hindu", "pescetarian", "kosher",
         "lactose-intolerant", "gluten-free"]
RESOURCE_TYPES = ["academic", "campus facilities", "tech support", "parking", "internet/WiFi",
                  "management", "club/org", "fundraising"]
CLASS_TIMINGS = [{"days": [2, 4], "times": [["11:00", "12:15"]]},
                 {"days": [0, 1, 3, 5, 6], "times": []}]


def make_anon_username() -> str:
    return (f"{random.choice(anon_username_fields).title()}_"
            f"{random.choice(anon_username_fields).title()}"
            f"{random.randint(0,9)}{random.randint(0,9)}")


def pick_rating(bias: float = 0.0) -> float:
    return float(min(5, max(1, round(random.gauss(3.6 + bias, 1.0) * 2) / 2)))


def past_time() -> datetime:  # skewed toward recent, up to about 6 years back
    days = int(2200 * random.random() ** 2)
    return now - timedelta(days=days, seconds=random.randint(0, 86399))


def pick_tags(group: str, rating: float) -> list[str]:
    good, bad = TAGS[group]
    if rating >= 4:
        return random.sample(good, random.randint(1, 3))
    if rating < 2.5:
        return random.sample(bad, random.randint(1, 3))
    return random.sample(good, 1) + random.sample(bad, 1)


def add_review(cur, student_id, school_id, group, rating, when) -> int:
    band = "pos" if rating >= 4 else "mid" if rating >= 2.5 else "neg"
    title, comment = random.choice(REVIEW_TEXT[band])
    anonymous = random.random() < 0.5
    deleted = min(now, when + timedelta(days=1)) if random.random() < 0.02 else None
    return insert(
        cur,
        "INSERT INTO Reviews_generic (student_id, school_id, rating, review_tags, review_title, "
        "review_comment, anonymous, anonymous_username, submitted, deleted_timestamp) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING review_id",
        (student_id, school_id, rating, pick_tags(group, rating), title, comment, anonymous,
         make_anon_username() if anonymous else None, when, deleted),
    )


def add_past_terms(cur, school_ids) -> None:
    for school_id in school_ids:
        for name, year, start, end in PAST_TERMS:
            insert(cur, "INSERT INTO Sessions (school_id, session_name, academic_year, "
                   "session_start, session_end) VALUES (%s,%s,%s,%s,%s) RETURNING session_id",
                   (school_id, name, year, start, end))


def add_extra_instructors(cur) -> None:
    """Two more instructors per department, teaching its course in every term."""
    cur.execute("""SELECT d.department_id, d.school_id, c.course_id,
                          (SELECT l.location_id FROM Locations l WHERE l.school_id = d.school_id
                           ORDER BY l.location_id LIMIT 1)
                   FROM Departments d JOIN Courses c ON c.department_id = d.department_id""")
    crn = 20000
    for dept_id, school_id, course_id, location_id in cur.fetchall():
        for k in range(2):
            insert(cur, "INSERT INTO Instructors (instructor_fname, instructor_lnames, "
                   "instructor_department, instructor_email, instructor_office, instructor_hours) "
                   "VALUES (%s,%s,%s,%s,%s,%s) RETURNING instructor_id",
                   ("TestFname", f"Test last name {k + 2}", dept_id,
                    f"test.prof{k+1}_{dept_id}@testuniversity.edu", location_id,
                    Jsonb([{"days": [1, 3], "times": [["13:00", "14:30"]]}])))
        cur.execute("SELECT instructor_id FROM Instructors WHERE instructor_department = %s",
                    (dept_id,))
        instructors = [row[0] for row in cur.fetchall()]
        cur.execute("SELECT session_id FROM Sessions WHERE school_id = %s", (school_id,))
        for (session_id,) in cur.fetchall():
            for instructor_id in instructors:
                crn += 1
                cur.execute("INSERT INTO Offerings (course_crn, course_id, location_id, "
                            "offering_session, class_timings, school_id, primary_instructor) "
                            "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                            (str(crn), course_id, location_id, session_id,
                             Jsonb(CLASS_TIMINGS), school_id, instructor_id))


def group_by_school(rows) -> dict:
    grouped: dict = {}
    for school_id, *rest in rows:
        grouped.setdefault(school_id, []).append(tuple(rest))
    return grouped


def add_educational(cur, student_id, school_id, offerings, bias, used) -> tuple | None:
    offering_id, dept_id, instructor_id, end = random.choice(offerings)
    key = (student_id, offering_id, instructor_id, dept_id)
    if key in used:
        return None
    used.add(key)
    bias.setdefault(instructor_id, random.uniform(-1, 1))
    rating = pick_rating(bias[instructor_id])
    when = min(now - timedelta(minutes=5), end + timedelta(days=random.randint(0, 45)))
    review_id = add_review(cur, student_id, school_id, "edu", rating, when)
    cur.execute("INSERT INTO Reviews_educational (review_id, student_id, offering_id, "
                "instructor_id, department_id, class_method, student_tips) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (review_id, student_id, offering_id, instructor_id, dept_id,
                 random.choice(("in-person", "hybrid", "online", "online with in-person exams")),
                 "start homework early, go to office hours"))
    return review_id, when, rating


def add_dining(cur, student_id, school_id, dining_ids, items_by_dining) -> tuple:
    dining_id = random.choice(dining_ids)
    items = random.sample(items_by_dining[dining_id], random.randint(1, 3))
    rating, when = pick_rating(), past_time()
    review_id = add_review(cur, student_id, school_id, "dining", rating, when)
    low = random.randint(5, 30)
    flag = lambda: random.choice((True, False))  # noqa: E731
    cur.execute(
        "INSERT INTO Reviews_dining (review_id, dining_id, ordered_items, diner_count, "
        "spent_range, order_method, cleanliness_rating, service_rating, spiciness_rating, "
        "recommended_food, avoid_food, accommodates_diets, drive_through, quick_service, "
        "recommend_couples, recommend_groups) "
        "VALUES (%s,%s,%s,%s,%s::int4range,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
        (review_id, dining_id, items, random.randint(1, 4), f"[{low},{low + 11})",
         random.choice(("dine-in", "drive-through", "pickup", "delivery", "other app delivery")),
         random.randint(2, 10) / 2, random.randint(2, 10) / 2, random.randint(2, 10) / 2,
         items[:1], random.sample(items_by_dining[dining_id], random.randint(0, 1)),
         random.sample(DIETS, random.randint(0, 3)), flag(), flag(), flag(), flag()))
    return review_id, when, rating


def add_resource(cur, student_id, school_id) -> tuple:
    rating, when = pick_rating(), past_time()
    review_id = add_review(cur, student_id, school_id, "resource", rating, when)
    cur.execute("INSERT INTO Reviews_resources (review_id, resource_type, campus_staff) "
                "VALUES (%s,%s,%s)", (review_id, random.choice(RESOURCE_TYPES), ["test staff"]))
    return review_id, when, rating


def add_votes_and_replies(cur, reviews, student_ids) -> None:
    for review_id, author, when, rating in reviews:
        others = [sid for sid in student_ids if sid != author]
        span = max(1, int((now - when).total_seconds()))
        for voter in random.sample(others, min(len(others), random.choice((0, 1, 2, 3, 5, 8)))):
            cur.execute("INSERT INTO Review_votes (review_id, voter_id, is_upvote, vote_time) "
                        "VALUES (%s,%s,%s,%s)",
                        (review_id, voter, random.random() < 0.35 + rating / 10,
                         when + timedelta(seconds=random.randint(0, span))))
        if others and random.random() < 0.25:
            anonymous = random.random() < 0.5
            cur.execute("INSERT INTO Review_replies (review_id, replier_id, anonymous_reply, "
                        "anonymous_username, reply_content, reply_time) "
                        "VALUES (%s,%s,%s,%s,%s,%s)",
                        (review_id, random.choice(others), anonymous,
                         make_anon_username() if anonymous else None,
                         random.choice(("Same experience here.", "Did the TA help?", "Thanks!")),
                         when + timedelta(seconds=random.randint(0, span))))


def add_reviews(cur) -> None:
    cur.execute("""SELECT o.school_id, o.offering_id, c.department_id, o.primary_instructor,
                          s.session_end
                   FROM Offerings o JOIN Courses c ON c.course_id = o.course_id
                   JOIN Sessions s ON s.session_id = o.offering_session
                   WHERE o.primary_instructor IS NOT NULL""")
    offerings = group_by_school(
        (school, off, dept, instr, datetime(end.year, end.month, end.day, tzinfo=UTC))
        for school, off, dept, instr, end in cur.fetchall())
    cur.execute("SELECT e.school_id, e.student_id FROM Enrolments e")
    students = [(sid, school) for school, sid in cur.fetchall()]
    cur.execute("SELECT l.school_id, dn.dining_id FROM Dining dn "
                "JOIN Locations l ON l.location_id = dn.location_id")
    grouped = group_by_school(cur.fetchall())
    dining = {school: [d for (d,) in rows] for school, rows in grouped.items()}
    cur.execute("SELECT dining_id, item_name FROM Dining_items")
    items_by_dining: dict = {}
    for dining_id, name in cur.fetchall():
        items_by_dining.setdefault(dining_id, []).append(name)
    bias: dict = {}
    cur.execute("SELECT student_id, offering_id, instructor_id, department_id "
                "FROM Reviews_educational")
    used: set = set(cur.fetchall())
    new_reviews = []
    for student_id, school_id in students:
        for _ in range(8):
            kind = random.choices(["edu", "dining", "resource"], [4, 2, 2])[0]
            if kind == "edu" and offerings.get(school_id):
                made = add_educational(
                    cur, student_id, school_id, offerings[school_id], bias, used)
            elif kind == "dining" and dining.get(school_id):
                made = add_dining(cur, student_id, school_id, dining[school_id], items_by_dining)
            else:
                made = add_resource(cur, student_id, school_id)
            if made:
                new_reviews.append((made[0], student_id, made[1], made[2]))
    add_votes_and_replies(cur, new_reviews, [sid for sid, _ in students])


def add_appointments(cur) -> None:
    cur.execute("SELECT d.school_id, i.instructor_id FROM Instructors i "
                "JOIN Departments d ON d.department_id = i.instructor_department")
    instructors = {k: [i for (i,) in v] for k, v in group_by_school(cur.fetchall()).items()}
    cur.execute("SELECT school_id, student_id FROM Enrolments")
    for school_id, student_id in cur.fetchall():
        for _ in range(random.randint(1, 3)):
            cur.execute("INSERT INTO appointments (student_id, instructor_id, appointment_date, "
                        "appointment_time, reason, status) VALUES (%s,%s,%s,%s,%s,%s)",
                        (student_id, random.choice(instructors[school_id]),
                         (now + timedelta(days=random.randint(-20, 20))).date(),
                         f"{random.randint(9, 16):02d}:00",
                         "Dummy appointment: question about coursework",
                         random.choice(("pending", "approved", "rejected", "cancelled"))))


def add_chats(cur) -> None:
    cur.execute("SELECT e.school_id, st.username FROM Enrolments e "
                "JOIN Students st ON st.student_id = e.student_id "
                "ORDER BY e.school_id, st.username")
    for school_id, rows in group_by_school(cur.fetchall()).items():
        names = [name for (name,) in rows]
        if len(names) < 2:
            continue
        group = insert(cur, "INSERT INTO chat_conversations (school_id, conversation_type, "
                       "conversation_name, created_by) VALUES (%s,'group',%s,%s) "
                       "RETURNING conversation_id",
                       (school_id, f"Test study group {school_id}", names[0]))
        for index, name in enumerate(names):
            cur.execute("INSERT INTO chat_members (conversation_id, username, member_role) "
                        "VALUES (%s,%s,%s)", (group, name, "owner" if index == 0 else "member"))
        count = random.randint(5, 15)
        for index in range(count):
            cur.execute("INSERT INTO chat_messages (conversation_id, sender_username, "
                        "message_text, sent_at) VALUES (%s,%s,%s,%s)",
                        (group, random.choice(names), f"Test group message {index}",
                         now - timedelta(minutes=(count - index) * random.randint(3, 60))))
        first, second = sorted(names[:2])
        direct = insert(cur, "INSERT INTO chat_conversations (school_id, conversation_type, "
                        "direct_user1, direct_user2, created_by) VALUES (%s,'direct',%s,%s,%s) "
                        "RETURNING conversation_id", (school_id, first, second, first))
        for name in (first, second):
            cur.execute("INSERT INTO chat_members (conversation_id, username) VALUES (%s,%s)",
                        (direct, name))
        for index in range(4):
            cur.execute("INSERT INTO chat_messages (conversation_id, sender_username, "
                        "message_text, sent_at) VALUES (%s,%s,%s,%s)",
                        (direct, (first, second)[index % 2], f"Test direct message {index}",
                         now - timedelta(minutes=(5 - index) * 7)))


def random_vector() -> str:
    return "[" + ",".join(f"{random.uniform(-1, 1):.4f}" for _ in range(384)) + "]"


def add_events_and_vectors(cur) -> None:
    cur.execute("SELECT e.school_id, st.username FROM Enrolments e "
                "JOIN Students st ON st.student_id = e.student_id ORDER BY e.school_id")
    for school_id, rows in group_by_school(cur.fetchall()).items():
        cur.execute("SELECT location_id FROM Locations WHERE school_id = %s "
                    "ORDER BY location_id LIMIT 1", (school_id,))
        location = cur.fetchone()
        cur.execute("INSERT INTO Events (event_name, time_recurring, event_location, "
                    "event_description, event_creator, event_tags, public_cost, student_cost) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                    (f"Weekly test meetup {school_id}",
                     Jsonb({"days": [1, 3], "times": [["18:00", "19:00"]]}),
                     location[0] if location else None, "Recurring test event", rows[0][0],
                     ["test", "recurring"], 0.00, 0.00))
    cur.execute("SELECT event_id FROM Events")
    for (event_id,) in cur.fetchall():
        cur.execute("INSERT INTO Event_embeddings (event_id, embedding, embed_text_hash, "
                    "model_name) VALUES (%s,%s::vector,%s,%s)",
                    (event_id, random_vector(), f"{random.getrandbits(128):032x}", "dummy-model"))
    cur.execute("SELECT data_type FROM information_schema.columns "
                "WHERE table_name = 'scraped_information' AND column_name = 'source_urls'")
    urls_are_array = cur.fetchone()[0] == "ARRAY"
    for index in range(5):
        url = f"https://test.edu/page{index}"
        cur.execute("INSERT INTO Scraped_information (source_urls, content, embedding, "
                    "information_title, content_hash) VALUES (%s,%s,%s::vector,%s,%s)",
                    ([url] if urls_are_array else url, f"Dummy scraped chunk {index}",
                     random_vector(), f"Dummy page {index}", f"{random.getrandbits(128):032x}"))


def insert_extra(cur: psycopg.Cursor) -> None:
    """Everything added after v0.6.0. Runs after insert_all, inside the same transaction."""
    cur.execute("SELECT school_id FROM Schools ORDER BY school_id")
    add_past_terms(cur, [row[0] for row in cur.fetchall()])
    add_extra_instructors(cur)
    add_reviews(cur)
    cur.execute("UPDATE Enrolments SET degree_level = "
                "(ARRAY['Associate','Bachelor''s','Master''s','Doctoral'])"
                "[1 + floor(random()*4)::int]")
    add_appointments(cur)
    add_chats(cur)
    add_events_and_vectors(cur)


def main():
    
    # if len(sys.argv) != 2:
    #     sys.exit("Please provide exactly one argument: the postgres DSN / connection string")
    # dsn = sys.argv[1]       
    
    parser = argparse.ArgumentParser()
    parser.add_argument("--dsn", required=True, help="DSN connection string to existing database")
    parser.add_argument("--reset",'-r', action="store_true", 
                        help="delete existing data in database?")
    parser.add_argument("--seed",'-s', type=int, default=67) #will be used if seed is used for RNG
    parser.add_argument("--num-users",'-n', type=int, default=20)
    args = parser.parse_args()


    if not args.reset:
        parser.error("the script needs --reset to run, to prevent duplicates of unique records.")

    if args.reset:
        environment = os.environ.get("APP_ENV")
        if environment not in {"development", "test"}:
            raise RuntimeError(
                "Database won't be truncated unless APP_ENV is development or test"
            )
    global user_count
    if args.num_users < 2:
        parser.error("--num-users must be >=2 for valid review vote data to be populated")
    user_count = args.num_users
    
    try:
        with psycopg.connect(args.dsn) as conn, conn.cursor() as cur:
            if args.reset:
                erase_data(cur)
            
            insert_all(cur)
            insert_extra(cur)
            conn.commit()
            print("Fresh dummy data inserted into database")


    except psycopg.errors.OperationalError as ex:
        sys.exit(f"Failed to connect to / write to database: {ex}")
    except psycopg.errors.UniqueViolation as ex:
        sys.exit(f"Failed to write to field due to unique constraint: {ex}")
    except psycopg.DatabaseError as ex:
        sys.exit(f"A stopping database failure ocurred: {ex}")


if __name__ == "__main__":
    main()