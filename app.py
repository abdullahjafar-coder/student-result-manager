import os
import re

from flask import Flask, redirect, render_template, request, session, url_for

app = Flask(__name__)

# Secret key for the session cookie. You can also set SECRET_KEY as a Vercel environment variable.
app.secret_key = os.environ.get("SECRET_KEY", "student-result-manager-secret-key")

# Tuple: subject names never change
SUBJECTS = ("Math", "English", "Urdu", "Science", "Computer")
MAX_MARKS = 100
MAX_NAME_LENGTH = 40
MAX_STUDENTS = 25   # the session cookie has a size limit, so students are capped


# ---------- Validation ----------

def validate_name(text):
    """Check the name: only letters and spaces, and not empty or spaces only."""
    name = " ".join(text.split())   # remove extra spaces

    if name == "":
        return None, "Name cannot be empty."
    if len(name) > MAX_NAME_LENGTH:
        return None, f"Name cannot be longer than {MAX_NAME_LENGTH} characters."

    for ch in name:                 # Loop: check every character
        if not (ch.isalpha() or ch == " "):
            return None, "Name can only contain letters and spaces (no numbers or symbols)."

    return name, None


def validate_mark(text, subject):
    """Check the marks: must be a number between 0 and 100."""
    text = text.strip()

    if text == "":
        return None, f"Please enter the marks for {subject}."

    # Only plain numbers are allowed (like 85, 72.5, -3)
    if not re.fullmatch(r"-?[0-9]+(\.[0-9]+)?", text):
        return None, f"'{text}' is not a number. Please enter numbers only."

    mark = float(text)
    if mark < 0:
        return None, "Marks cannot be less than 0."
    if mark > MAX_MARKS:
        return None, f"Marks cannot be more than {MAX_MARKS}."

    if mark.is_integer():
        mark = int(mark)
    return mark, None


# ---------- Functions ----------

def recursive_total(marks):
    """Recursion: total of the marks list (base case: empty list = 0)."""
    if len(marks) == 0:
        return 0
    return marks[0] + recursive_total(marks[1:])


def calculate_grade(percentage):
    """if / elif / else: find the grade from the percentage."""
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
    """Dictionary: all the data of one student."""
    total = recursive_total(marks)
    percentage = round(total / (len(SUBJECTS) * MAX_MARKS) * 100, 2)
    return {
        "name": name,
        "marks": marks,
        "total": total,
        "percentage": percentage,
        "grade": calculate_grade(percentage),
    }


def rank_students(students):
    """Sort students by total and give each one a rank."""
    ranked = sorted(students, key=lambda s: s["total"], reverse=True)
    for position, student in enumerate(ranked, start=1):
        student["rank"] = position
    return ranked


def find_topper(students):
    """Student(s) with the highest total (all of them if there is a tie)."""
    if len(students) == 0:
        return []
    highest = students[0]["total"]
    for student in students:
        if student["total"] > highest:
            highest = student["total"]
    return [s["name"] for s in students if s["total"] == highest]


def subject_averages(students):
    """Dictionary: class average of each subject."""
    averages = {}
    for index, subject in enumerate(SUBJECTS):
        subject_total = 0
        for student in students:
            subject_total += student["marks"][index]
        averages[subject] = round(subject_total / len(students), 2)
    return averages


# ---------- Steps ----------

def current_step():
    """Which step is running now: name -> marks -> more -> result."""
    if session.get("finished"):
        return "result"
    if session.get("ask_more"):
        return "more"
    if session.get("name") is None:
        return "name"
    return "marks"


# ---------- Routes ----------

@app.route("/", methods=["GET", "POST"])
def index():
    step = current_step()
    error = None
    value = ""   # what the user typed, shown again if there is an error

    if request.method == "POST":
        # If this is an old or double submit, send the user back to the correct step
        if request.form.get("step") != step:
            return redirect(url_for("index"))

        if step == "name":
            value = request.form.get("name", "")
            name, error = validate_name(value)
            if error is None:
                session["name"] = name
                session["marks"] = []
                return redirect(url_for("index"))

        elif step == "marks":
            marks = list(session.get("marks", []))
            subject = SUBJECTS[len(marks)]
            value = request.form.get("mark", "")
            mark, error = validate_mark(value, subject)
            if error is None:
                marks.append(mark)
                if len(marks) == len(SUBJECTS):
                    # Student is complete: save, then ask about another student
                    saved = list(session.get("students", []))
                    saved.append({"name": session["name"], "marks": marks})
                    session["students"] = saved
                    session["name"] = None
                    session["marks"] = []
                    session["ask_more"] = True
                else:
                    session["marks"] = marks
                return redirect(url_for("index"))

        elif step == "more":
            saved = session.get("students", [])
            if request.form.get("action") == "add" and len(saved) < MAX_STUDENTS:
                session["ask_more"] = False
            else:
                session["finished"] = True
            return redirect(url_for("index"))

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

    if step == "marks":
        marks = session.get("marks", [])
        context["name"] = session.get("name")
        context["entered"] = marks
        context["subject"] = SUBJECTS[len(marks)]
        context["position"] = len(marks) + 1

    if step == "result":
        students = [build_student(s["name"], s["marks"]) for s in saved]
        students = rank_students(students)
        context["students"] = students
        context["toppers"] = find_topper(students)
        context["averages"] = subject_averages(students)

    return render_template("index.html", **context)


@app.route("/reset")
def reset():
    """Clear everything and start again from the beginning."""
    session.clear()
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
