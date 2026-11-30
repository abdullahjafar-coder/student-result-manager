import os
import re

from flask import Flask, redirect, render_template, request, session, url_for

app = Flask(__name__)

# Session (cookie) ke liye secret key. Vercel mein SECRET_KEY environment variable bhi laga sakte hain.
app.secret_key = os.environ.get("SECRET_KEY", "student-result-manager-secret-key")

# Tuple: subjects ke naam change nahi hote
SUBJECTS = ("Math", "English", "Urdu", "Science", "Computer")
MAX_MARKS = 100
MAX_NAME_LENGTH = 40
MAX_STUDENTS = 25   # cookie ka size limit hota hai, is liye students ki hadd


# ---------- Validation ----------

def validate_name(text):
    """Naam check: sirf letters aur space, khali ya sirf space nahi."""
    name = " ".join(text.split())   # extra spaces hata do

    if name == "":
        return None, "Naam khali nahi ho sakta."
    if len(name) > MAX_NAME_LENGTH:
        return None, f"Naam {MAX_NAME_LENGTH} characters se zyada nahi ho sakta."

    for ch in name:                 # Loop: har character check karo
        if not (ch.isalpha() or ch == " "):
            return None, "Naam mein sirf letters aur space ho sakte hain (number ya symbol nahi)."

    return name, None


def validate_mark(text, subject):
    """Marks check: number hon aur 0 se 100 ke darmiyan hon."""
    text = text.strip()

    if text == "":
        return None, f"{subject} ke marks likhein."

    # Sirf aam number (jaise 85, 72.5, -3) allow hai
    if not re.fullmatch(r"-?[0-9]+(\.[0-9]+)?", text):
        return None, f"'{text}' number nahi hai. Sirf number likhein."

    mark = float(text)
    if mark < 0:
        return None, "Marks 0 se kam nahi ho sakte."
    if mark > MAX_MARKS:
        return None, f"Marks {MAX_MARKS} se zyada nahi ho sakte."

    if mark.is_integer():
        mark = int(mark)
    return mark, None


# ---------- Functions ----------

def recursive_total(marks):
    """Recursion: list ke marks ka total (base case: khali list = 0)."""
    if len(marks) == 0:
        return 0
    return marks[0] + recursive_total(marks[1:])


def calculate_grade(percentage):
    """if / elif / else: percentage se grade nikalna."""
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
    """Dictionary: ek student ka poora data."""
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
    """Total ke hisab se students ko order mein lagana aur rank dena."""
    ranked = sorted(students, key=lambda s: s["total"], reverse=True)
    for position, student in enumerate(ranked, start=1):
        student["rank"] = position
    return ranked


def find_topper(students):
    """Sab se zyada total wale student(s) (barabar hon to sab)."""
    if len(students) == 0:
        return []
    highest = students[0]["total"]
    for student in students:
        if student["total"] > highest:
            highest = student["total"]
    return [s["name"] for s in students if s["total"] == highest]


def subject_averages(students):
    """Dictionary: har subject ka class average."""
    averages = {}
    for index, subject in enumerate(SUBJECTS):
        subject_total = 0
        for student in students:
            subject_total += student["marks"][index]
        averages[subject] = round(subject_total / len(students), 2)
    return averages


# ---------- Steps ----------

def current_step():
    """Abhi kaun sa step chal raha hai: name -> marks -> more -> result."""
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
    value = ""   # galti ki surat mein user ka likha hua wapas dikhane ke liye

    if request.method == "POST":
        # Purana / double submit ho to dobara sahi step par bhej do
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
                    # Student ka data mukammal: save karo, phir poochho aur student?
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
    """Sab kuch saaf kar ke naye sire se shuru."""
    session.clear()
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
