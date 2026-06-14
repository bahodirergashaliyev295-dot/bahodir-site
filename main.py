# main.py
# main.py faylining eng tepasida
from database.db import get_cursor, init_db # init_db ni ham import qiling

# Dastur boshlanganda bazani yaratish uchun:
init_db()
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

# database/db.py ichidagi funksiyalarni chaqiramiz
from database.db import init_db, add_user, check_user, get_subjects, get_user_results, update_password, get_questions_by_subject, check_answers_and_save

app = FastAPI()
templates = Jinja2Templates(directory="templates")

init_db()

@app.get("/", response_class=HTMLResponse)
def home_page(request: Request):
    # request alohida birinchi argument sifatida beriladi
    return templates.TemplateResponse(request=request, name="home.html")

@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse(request=request, name="register.html")

@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request=request, name="login.html")

@app.get("/cabinet", response_class=HTMLResponse)
def cabinet_page(request: Request, user: str = "Mehmon", tab: str = "subjects", msg: str = None):
    subjects_list = get_subjects()
    results_list = get_user_results(user)
    
    return templates.TemplateResponse(
        request=request, 
        name="cabinet.html", 
        context={
            "username": user, 
            "subjects": subjects_list, 
            "results": results_list, 
            "active_tab": tab, 
            "msg": msg
        }
    )

@app.get("/start-test", response_class=HTMLResponse)
def start_test(request: Request, user: str, subject: str):
    # Diqqat! Bu yerda get_questions_by_subject funksiyasiga 'user' (username) ham uzatildi
    # Shunda funksiya aynan shu foydalanuvchi yechmagan savollarni ajratib oladi
    questions_list = get_questions_by_subject(subject, user) 
    
    return templates.TemplateResponse(
        request=request, 
        name="test.html", 
        context={
            "username": user,
            "subject_name": subject,
            "questions": questions_list
        }
    )

@app.post("/submit-test")
async def submit_test(request: Request):
    form_data = await request.form()
    username = form_data.get("username")
    subject_name = form_data.get("subject_name")
    
    # Foydalanuvchi javoblarini lug'at ko'rinishida yig'ib olish
    user_answers = {}
    for key, value in form_data.items():
        if key.startswith("q_"):
            # Savol id'sini ajratib olish (q_1 -> 1)
            q_id = int(key.split("_")[1])
            user_answers[q_id] = value
            
    # Bazaga saqlash funksiyasini chaqirish
    check_answers_and_save(username, subject_name, user_answers)
    
    # Natijalarni ko'rsatish sahifasiga emas, kabinetga yo'naltirish
    return RedirectResponse(url=f"/cabinet?user={username}", status_code=303)

@app.post("/register")
def do_register(username: str = Form(...), password: str = Form(...)):
    if add_user(username, password):
        return RedirectResponse(url="/login", status_code=303)
    return RedirectResponse(url="/register", status_code=303)

@app.post("/login")
def do_login(username: str = Form(...), password: str = Form(...)):
    user = check_user(username, password)
    if user:
        return RedirectResponse(url=f"/cabinet?user={username}&tab=subjects", status_code=303)
    return RedirectResponse(url="/login", status_code=303)

@app.post("/update-password")
def change_pass(username: str = Form(...), old_password: str = Form(...), new_password: str = Form(...)):
    if update_password(username, old_password, new_password):
        return RedirectResponse(url=f"/cabinet?user={username}&tab=settings&msg=success", status_code=303)
    return RedirectResponse(url=f"/cabinet?user={username}&tab=settings&msg=error", status_code=303)