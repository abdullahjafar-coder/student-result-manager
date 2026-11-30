import os      # read environment variables
import re      # regular expressions (pattern check for marks)

from flask import Flask, redirect, render_template, request, session, url_for

app = Flask(__name__)   # create the web app

# Secret key: needed to protect the session cookie
app.secret_key = os.environ.get("SECRET_KEY", "student-result-manager-secret-key")

# Tuple: subject names never change
SUBJECTS = ("Math", "English", "Urdu", "Science", "Computer")
MAX_MARKS = 100         # maximum marks per subject
MAX_NAME_LENGTH = 40    # longest name allowed
MAX_STUDENTS = 25       # cookie size limit, so students are capped


# ---------- Validation ----------

def validate_name(text):
    """Check the name: only letters and spaces, not empty."""
    name = " ".join(text.split())   # remove extra spaces (also fixes spaces-only input)

    if name == "":                  # nothing left after cleaning
        return None, "Name cannot be empty."
    if len(name) > MAX_NAME_LENGTH:  # too long
        return None, f"Name cannot be longer than {MAX_NAME_LENGTH} characters."

    for ch in name:                 # Loop: check every character
        if not (ch.isalpha() or ch == " "):   # only letters or space allowed
            return None, "Name can only contain letters and spaces (no numbers or symbols)."

    return name, None               # (clean name, no error)


def validate_mark(text, subject):
    """Check the marks: must be a number from 0 to 100."""
    text = text.strip()             # remove spaces around the input

    if text == "":                  # nothing typed
        return None, f"Please enter the marks for {subject}."

    # Pattern check: only plain numbers like 85, 72.5, -3 (blocks abc, nan, 1e2)
    if not re.fullmatch(r"-?[0-9]+(\.[0-9]+)?", text):
        return None, f"'{text}' is not a number. Please enter numbers only."

    mark = float(text)              # safe to convert now
    if mark < 0:                    # range check: lower limit
        return None, "Marks cannot be less than 0."
    if mark > MAX_MARKS:            # range check: upper limit
        return None, f"Marks cannot be more than {MAX_MARKS}."

    if mark.is_integer():           # show 80 instead of 80.0
        mark = int(mark)
    return mark, None               # (valid mark, no error)


# ---------- Functions ----------

def recursive_total(marks):
    """Recursion: total of the marks list."""
    if len(marks) == 0:             # base case: empty list = 0
        return 0
    return marks[0] + recursive_total(marks[1:])   # first mark + total of the rest


def calculate_grade(percentage):
    """if / elif / else: grade from percentage."""
    if percentage >= 85:
        return "A+"
    elif percentage >= 75:
        return "A"
    elif percentage >= 65:
        return "B"
    elif percentage >= 50:
        return "C"
    elif percentage >= 40:
        return "D"
    else:
        return "Fail"


def build_student(name, marks):
    """Dictionary: all data of one student."""
    total = recursive_total(marks)  # sum of all marks
    percentage = round(total / (len(SUBJECTS) * MAX_MARKS) * 100, 2)   # total out of 500
    return {
        "name": name,
        "marks": marks,
        "total": total,
        "percentage": percentage,
        "grade": calculate_grade(percentage),
    }


def rank_students(students):
    """Sort by total (highest first) and give ranks."""
    ranked = sorted(students, key=lambda s: s["total"], reverse=True)   # highest total first
    for position, student in enumerate(ranked, start=1):   # Loop: rank starts at 1
        student["rank"] = position
    return ranked


def find_topper(students):
    """Student(s) with the highest total (all of them if tied)."""
    if len(students) == 0:
        return []
    highest = students[0]["total"]
    for student in students:        # Loop: find the highest total
        if student["total"] > highest:
            highest = student["total"]
    return [s["name"] for s in students if s["total"] == highest]   # everyone with that total


def subject_averages(students):
    """Dictionary: class average of each subject."""
    averages = {}
    for index, subject in enumerate(SUBJECTS):   # Loop: each subject
        subject_total = 0
        for student in students:                 # Loop: add that subject's marks of every student
            subject_total += student["marks"][index]
        averages[subject] = round(subject_total / len(students), 2)
    return averages


# ---------- Steps ----------

def current_step():
    """Find the current step: name -> marks -> more -> result."""
    if session.get("finished"):         # result already requested
        return "result"
    if session.get("ask_more"):         # a student just completed
        return "more"
    if session.get("name") is None:     # no name saved yet
        return "name"
    return "marks"                      # name saved, collecting marks


# ---------- Routes ----------

@app.route("/", methods=["GET", "POST"])   # main page (GET = show, POST = submit)
def index():
    step = current_step()
    error = None
    value = ""   # what the user typed (shown again if there is an error)

    if request.method == "POST":
        # Old page or double click: send the user to the correct step
        if request.form.get("step") != step:
            return redirect(url_for("index"))

        if step == "name":
            value = request.form.get("name", "")
            name, error = validate_name(value)
            if error is None:                   # valid: save name, start marks
                session["name"] = name
                session["marks"] = []
                return redirect(url_for("index"))

        elif step == "marks":
            marks = list(session.get("marks", []))   # marks entered so far
            subject = SUBJECTS[len(marks)]           # the subject being asked now
            value = request.form.get("mark", "")
            mark, error = validate_mark(value, subject)
            if error is None:                   # valid: store this mark
                marks.append(mark)
                if len(marks) == len(SUBJECTS):  # all subjects done
                    saved = list(session.get("students", []))
                    saved.append({"name": session["name"], "marks": marks})   # save the student
                    session["students"] = saved
                    session["name"] = None       # reset for the next student
                    session["marks"] = []
                    session["ask_more"] = True   # ask: add another student?
                else:
                    session["marks"] = marks     # keep going: next subject
                return redirect(url_for("index"))

        elif step == "more":
            saved = session.get("students", [])
            if request.form.get("action") == "add" and len(saved) < MAX_STUDENTS:
                session["ask_more"] = False      # go back to asking for a name
            else:
                session["finished"] = True       # show the result
            return redirect(url_for("index"))

    # Data sent to the HTML page
    saved = session.get("students", [])
    context = {
        "step": step,
        "subjects": SUBJECTS,
        "max_marks": MAX_MARKS,
        "max_name_length": MAX_NAME_LENGTH,
        "can_add_more": len(saved) < MAX_STUDENTS,
        "saved_names": [s["name"] for s in saved],
        "error": error,
        "value": value,
    }

    if step == "marks":                          # extra data for the marks page
        marks = session.get("marks", [])
        context["name"] = session.get("name")
        context["entered"] = marks               # marks already entered
        context["subject"] = SUBJECTS[len(marks)]
        context["position"] = len(marks) + 1     # e.g. subject 2 of 5

    if step == "result":                         # extra data for the result page
        students = [build_student(s["name"], s["marks"]) for s in saved]
        students = rank_students(students)
        context["students"] = students
        context["toppers"] = find_topper(students)
        context["averages"] = subject_averages(students)

    return render_template("index.html", **context)   # show templates/index.html


@app.route("/reset")
def reset():
    """Clear all data and start again."""
    session.clear()
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)   # run locally with: python app.py
