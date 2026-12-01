<div dir="rtl">

# מדריך צוות CARTY: עבודה עם Branch, Pull Request ו-Code Review

מדריך זה מבוסס על מדריך ה-PR הרשמי של הקורס (`yair-go/basicTemplate/docs/PR_GUIDE`) ומותאם לפרויקט **CARTY** (`Neriael12/carty`).

---

## התהליך המלא בקצרה
```text
main מעודכן → branch חדש → קוד ובדיקה בדוקר → status/diff → commit → push → Pull Request → Code Review + Approve → Merge → ניקוי branch
```

---

## 1. הכנה חד-פעמית (לכל חבר צוות)
1. בדקו ש-Git מותקן (`git --version`) והגדירו שם ומייל:
   ```powershell
   git config --global user.name "השם שלכם"
   git config --global user.email "המייל שלכם ב-GitHub"
   ```
2. אשרו את ההזמנה ל-Collaborator במאגר `https://github.com/Neriael12/carty`.
3. צרו עותק מקומי + קובץ `.env` אישי בתיקיית `carty/` (אל תעלו את `.env` ל-Git לעולם!).

---

## 2. שלבי העבודה בכל משימה / תכונה

### שלב א': מתחילים מ-`main` מעודכן ופותחים Branch נפרד
```powershell
git checkout main
git pull
git checkout -b feature/your-name-check
```
> בשלב ד' (לאחר חיבור Azure Boards ל-GitHub), מומלץ ליצור את הענף ישירות מתוך המשימה ב-Backlog לפי התבנית `feature/<task-id>-<short-desc>`.

### שלב ב': כותבים קוד ובודקים מקומית ב-Docker
לעולם לא מגישים PR בלי להריץ ולבדוק מקומית:
```powershell
docker compose up --build
```
בדקו בדפדפן:
* אתר ה-Frontend: `http://localhost:5173`
* תיעוד ה-Backend (Swagger): `http://localhost:8000/docs`

### שלב ג': בודקים מה השתנה ושומרים Commit
```powershell
git status -s
git diff
```
וודאו שקובץ `.env` **אינו** מופיע ברשימת הקבצים!
```powershell
git add <קבצים ששיניתם>
git commit -m "Add E2E filter check for infra_checks"
```
*(בשלב ד' חובה לכלול `AB#<מספר-משימה>` בהודעת ה-Commit, למשל `Add login form AB#123`.)*

### שלב ד': דוחפים ל-GitHub ופותחים Pull Request
```powershell
git push -u origin feature/your-name-check
```
1. היכנסו ל-GitHub ולחצו על **Compare & pull request** (`base: main ← compare: feature/...`).
2. מלאו את **תבנית ה-PR** (מה השתנה ואיך בדקתם ב-Docker).
3. בצד ימין תחת **Reviewers**, בחרו חבר צוות ל-Code Review ולחצו **Create pull request**.

### שלב ה': Code Review ואישור (`Approve`)
* **אי אפשר לאשר PR שפתחתם בעצמכם**, וענף `main` חסום למיזוג ללא אישור (`1 approval`).
* הבודק נכנס ל-**Files changed**, מעיר על הקוד או לוחץ **Review changes -> Approve**.
* אם התבקשו תיקונים: מתקנים מקומית, עושים `commit` ו-`push` לאותו ענף (ה-PR מתעדכן לבד), ואז מבקשים בדיקה חוזרת.

### שלב ו': Merge ומחיקת הענף הישן
1. אחרי שמתקבל `Approve`, לוחצים **Merge pull request -> Confirm merge**, ומיד **Delete branch** ב-GitHub.
2. במחשב המקומי מסנכרנים ומוחקים את הענף הישן:
   ```powershell
   git checkout main
   git pull
   git branch -d feature/your-name-check
   git fetch --prune
   ```

</div>
