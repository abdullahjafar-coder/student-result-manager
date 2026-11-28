from flask import Flask, render_template, request

app = Flask(__name__)

# Tuple: subjects ke naam change nahi hote
SUBJECTS = ("Math", "English", "Urdu", "Science", "Computer")
MAX_MARKS = 100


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


def parse_students(text):
    """Textbox ki har line ko student dictionary mein badalna."""
    students = []   # List: sab students
    errors = []     # List: galtiyan

    lines = text.strip().splitlines()
    for number, line in enumerate(lines, start=1):   # Loop
        line = line.strip()
        if line == "":
            continue

        parts = [p.strip() for p in line.split(",")]

        if len(parts) != len(SUBJECTS) + 1:
            errors.append(
                f"Line {number}: naam aur {len(SUBJECTS)} subjects ke marks chahiye."
            )
            continue

        name = parts[0]
        if name == "":
            errors.append(f"Line {number}: naam khali hai.")
            continue

        marks = []
        valid = True
        for value in parts[1:]:                       # Loop
            try:
                mark = float(value)
            except ValueError:
                errors.append(f"Line {number}: '{value}' number nahi hai.")
                valid = False
                break
            if mark < 0 or mark > MAX_MARKS:
                errors.append(f"Line {number}: marks 0 se {MAX_MARKS} ke darmiyan hon.")
                valid = False
                break
            if mark.is_integer():
                mark = int(mark)
            marks.append(mark)

        if not valid:
            continue

        total = recursive_total(marks)
        percentage = round(total / (len(SUBJECTS) * MAX_MARKS) * 100, 2)

        # Dictionary: ek student ka poora data
        student = {
            "name": name,
            "marks": marks,
            "total": total,
            "percentage": percentage,
            "grade": calculate_grade(percentage),
        }
        students.append(student)

    return students, errors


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


# ---------- Route ----------

SAMPLE = """Ali, 80, 70, 90, 85, 75
Sara, 92, 88, 95, 90, 97
Usman, 35, 40, 30, 45, 38"""


@app.route("/", methods=["GET", "POST"])
def index():
    text = SAMPLE
    students, errors = [], []
    toppers, averages = [], {}

    if request.method == "POST":
        text = request.form.get("students", "")
        students, errors = parse_students(text)
        if len(students) > 0:
            students = rank_students(students)
            toppers = find_topper(students)
            averages = subject_averages(students)
        elif len(errors) == 0:
            errors.append("Kam az kam ek student ka data likhein.")

    return render_template(
        "index.html",
        subjects=SUBJECTS,
        text=text,
        students=students,
        errors=errors,
        toppers=toppers,
        averages=averages,
    )


if __name__ == "__main__":
    app.run(debug=True)
