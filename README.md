# CARTY – אפליקציית קארפול חכמה לאירועים

מערכת המחברת בין נהגים לטרמפיסטים המגיעים לאותו אירוע, תוך שמירה על פרטיות המשתמשים עד לאישור הנסיעה.

---

## מבנה תיקיות התשתית (שלב ג1)
```text
carty/
├── frontend/              # ממשק המשתמש ב-React + Vite (פורט 5173)
│   └── Dockerfile
├── backend/               # שרת API ב-Python + FastAPI (פורט 8000)
│   └── Dockerfile
├── supabase/              # סכמת בסיס הנתונים (schema.sql) להרצה ב-Supabase
├── docs/
│   └── PR_GUIDE.md        # מדריך צעד-אחר-צעד לעבודה עם Branch, Pull Request ו-Code Review
├── .github/
│   └── pull_request_template.md
├── docker-compose.yml     # הרצת שני המיכלים (frontend + backend) יחד
├── .env.example           # תבנית למשתני סביבה (הקובץ .env האמיתי נשמר מקומית בלבד)
└── .gitignore             # החרגת .env, node_modules, __pycache__
```

---

## דרישות מוקדמות
1. התקנת **Docker Desktop** (וודאו שהוא פועל ברקע לפני הרצת הפקודות).
2. **Git** מותקן במחשב (מומלץ גם `gh` – GitHub CLI).
3. חשבון וגישה כ-Collaborator למאגר ב-GitHub ולפרויקט המשותף ב-**Supabase**.

---

## הוראות התקנה והרצה מקומית

### 1. שכפול המאגר (Clone)
```powershell
git clone https://github.com/Neriael12/carty.git
cd carty
```

### 2. הגדרת קובץ הסודות (`.env`)
העתיקו את `.env.example` לקובץ חדש בשם `.env` בתיקיית השורש (`carty/`):
```powershell
copy .env.example .env
```
פתחו את `.env` והזינו את הערכים מפרויקט ה-Supabase המשותף (`Project Settings -> API`):
```env
SUPABASE_URL=https://YOUR_PROJECT_ID.supabase.co
SUPABASE_KEY=YOUR_SUPABASE_KEY
VITE_API_URL=http://localhost:8000
```
> ⚠️ **חשוב:**
> * הקובץ `.env` מופיע ב-`.gitignore` ו**אסור להעלות אותו ל-GitHub!**
> * בשרת (`Backend`) מומלץ לעבוד עם מפתח **`service_role`** (במיוחד כשמפעילים Row Level Security – RLS ב-Supabase, כדי לא לקבל שגיאת `42501`).

### 3. בנייה והרצה עם Docker Compose
הריצו בטרמינל מתוך תיקיית השורש (`carty/`):
```powershell
docker compose up --build
```
לאחר שהמיכלים עולים:
* **Frontend:** פתחו בדפדפן את `http://localhost:5173`
* **Backend Health Check:** `http://localhost:8000/api/health`
* **Backend API / Swagger Docs:** `http://localhost:8000/docs`

לעצירת השירותים:
```powershell
docker compose down
```

---

## מדיניות Pull Requests (PR) ונוהל עבודה בצוות
ענף `main` מוגן ב-GitHub: **אין לדחוף קוד ישירות ל-`main`!**
מדריך מלא ומפורט נמצא בקובץ [docs/PR_GUIDE.md](docs/PR_GUIDE.md). בקצרה:
1. מתחילים מ-`main` מעודכן:
   ```powershell
   git checkout main
   git pull
   git checkout -b feature/<name-or-task>
   ```
2. מפתחים, מריצים `docker compose up --build` ובודקים בדפדפן ש-`http://localhost:5173` ו-`http://localhost:8000/docs` עובדים בלי שגיאות.
3. בודקים `git status -s` (לוודא ש-`.env` לא נכנס!), שומרים `commit` ודוחפים את הענף:
   ```powershell
   git add <files>
   git commit -m "Describe the change clearly"
   git push -u origin feature/<name-or-task>
   ```
   *(בכניסה לשלב ד' לאחר חיבור Azure Boards ל-GitHub: יש לכלול `AB#<מספר-משימה>` בכל Commit ו-`Fixes AB#<מספר-משימה>` בתיאור ה-PR.)*
4. פותחים **Pull Request** לענף `main` (ממלאים את תבנית ה-PR ומבקשים **Reviewer** מחבר צוות).
5. ממזגים (`Merge`) **אך ורק לאחר אישור (`Approve`)** ב-Code Review, ולאחר מכן מעדכנים את `main` המקומי ומוחקים את הענף (`git checkout main && git pull && git branch -d ...`).

---

## חלוקת בדיקות התשתית בצוות (שלב ג1 – E2E)
כל חבר צוות פותח ענף נפרד, מוסיף בקשת קריאה או כתיבה פשוטה ממסך הפתיחה מול טבלת `infra_checks` ב-Supabase, בודק מקצה לקצה בדוקר ופותח PR:
* **נריה אלבז:** הקמת השלד, Docker Compose, חיבור Supabase ונקודות הקצה `/api/health` ו-`/api/infra-checks`.
* **אייל מרסיאנו:** הוספת בקשת בדיקה ממסך הפתיחה (למשל סינון/קריאה לפי שם חבר צוות).
* **יוסף שמידט:** הוספת בקשת בדיקה ממסך הפתיחה (למשל עדכון רשומת בדיקה).
* **נועם נהוראי אלון:** הוספת בקשת בדיקה ממסך הפתיחה (למשל ספירת רשומות / חיפוש).
* **מאיר פיינטוך:** הוספת בקשת בדיקה ממסך הפתיחה (למשל מחיקת רשומת בדיקה / תצוגת סטטיסטיקה).
