import json, os, secrets, uuid
from datetime import date, timedelta
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import config, database, seed
from services import gemini_service as gem, video_service, nutrition_service
from services.gemini_service import AIError
from utils.authentication import login_required, csrf_token, check_csrf
from utils.image_processing import validate_and_shrink

def create_app(db_path=None):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=config.SECRET_KEY, MAX_CONTENT_LENGTH=config.MAX_UPLOAD,
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
    if db_path: config.DATABASE_PATH = db_path
    database.init_db(); c = database.connect(); seed.seed(c); c.close()
    app.jinja_env.globals["csrf_token"] = csrf_token
    app.before_request(check_csrf)

    @app.after_request
    def headers(r):
        r.headers["X-Content-Type-Options"] = "nosniff"; r.headers["X-Frame-Options"] = "DENY"; return r

    def db(): return database.connect()
    def uid(): return session["uid"]
    def get_recipe(c, rid):
        r = c.execute("SELECT * FROM recipes WHERE id=? AND (user_id=? OR user_id IS NULL)", (rid, session.get("uid"))).fetchone()
        if not r: abort(404)
        return r, json.loads(r["data"])
    def render(t, bg="default", **k): return render_template(t, bg=bg, **k)

    @app.errorhandler(413)
    def too_big(e): flash("Image is larger than 5 MB.", "error"); return redirect(url_for("upload"))

    @app.route("/")
    def home(): return render("home.html", "home")

    @app.route("/register", methods=["GET","POST"])
    def register():
        if request.method == "POST":
            n, e, p, p2 = (request.form.get(k, "").strip() for k in ("name","email","password","confirm"))
            e = e.lower()
            err = (not n and "Enter your full name.") or ("@" not in e and "Enter a valid email.") or \
                  (len(p) < 8 and "Password needs at least 8 characters.") or (p != p2 and "Passwords do not match.")
            if err: flash(err, "error")
            else:
                c = db()
                if c.execute("SELECT 1 FROM users WHERE email=?", (e,)).fetchone(): flash("That email is already registered.", "error")
                else:
                    cur = c.execute("INSERT INTO users(name,email,password_hash) VALUES(?,?,?)", (n, e, generate_password_hash(p)))
                    c.commit(); session.clear(); session["uid"] = cur.lastrowid; session["name"] = n
                    return redirect(url_for("profile"))
        return render("register.html", "auth")

    @app.route("/login", methods=["GET","POST"])
    def login():
        if request.method == "POST":
            c = db(); u = c.execute("SELECT * FROM users WHERE email=?", (request.form.get("email","").strip().lower(),)).fetchone()
            if u and check_password_hash(u["password_hash"], request.form.get("password","")):
                session.clear(); session["uid"] = u["id"]; session["name"] = u["name"]
                nxt = request.args.get("next", "")
                return redirect(nxt if nxt.startswith("/") and not nxt.startswith("//") else url_for("profile"))
            flash("Email or password is incorrect.", "error")
        return render("login.html", "auth")

    @app.post("/logout")
    def logout(): session.clear(); return redirect(url_for("home"))

    @app.route("/profile")
    @login_required
    def profile():
        c = db(); u = c.execute("SELECT name,email,created_at FROM users WHERE id=?", (uid(),)).fetchone()
        n = {t: c.execute(f"SELECT COUNT(*) FROM {t} WHERE user_id=?", (uid(),)).fetchone()[0] for t in ("saved_recipes","favourites","meal_planner")}
        return render("profile.html", "profile", u=u, n=n)

    # ---- ingredient recognition
    @app.route("/upload", methods=["GET","POST"])
    @login_required
    def upload():
        if request.method == "POST":
            f = request.files.get("image")
            if not f or not f.filename: flash("Choose an image first, or type ingredients below.", "error"); return redirect(url_for("upload"))
            try: data, mime = validate_and_shrink(f.read())
            except ValueError as e: flash(str(e), "error"); return redirect(url_for("upload"))
            try: items = gem.recognise_ingredients(data, mime); status = "ok"
            except AIError as e:
                items = []; status = "failed"
                flash(f"Recognition failed: {e} Enter your ingredients manually.", "error")
            c = db(); c.execute("INSERT INTO ingredient_uploads(user_id,filename,detected,status) VALUES(?,?,?,?)",
                                (uid(), f.filename[:100], json.dumps(items), status)); c.commit()
            session["detected"] = items
            return redirect(url_for("confirm"))
        return render("upload.html", "upload")

    @app.route("/confirm", methods=["GET","POST"])
    @login_required
    def confirm():
        if request.method == "POST":
            items = [i.strip() for i in request.form.get("ingredients","").replace("\n", ",").split(",") if i.strip()]
            if not items: flash("Add at least one ingredient.", "error")
            else: session["confirmed"] = items[:30]; return redirect(url_for("ai_recipes"))
        return render("confirm.html", "upload", detected=session.get("detected", []))

    # ---- AI recipes
    @app.route("/ai-recipes", methods=["GET","POST"])
    @login_required
    def ai_recipes():
        if request.method == "POST":
            f = request.form
            ings = [i.strip() for i in f.get("ingredients","").split(",") if i.strip()]
            if not ings: flash("Enter at least one ingredient.", "error")
            else:
                try:
                    r = gem.generate_recipe(ings, f.get("cuisine","Any"), f.get("category","Dinner"), f.get("diet","None"),
                                            int(f.get("minutes") or 30), f.get("difficulty","Easy"), int(f.get("servings") or 2))
                    c = db(); cur = c.execute("INSERT INTO recipes(user_id,title,cuisine,category,theme,data) VALUES(?,?,?,?,?,?)",
                        (uid(), r["name"], r["cuisine"], r["category"], gem.theme_for(r["name"], r["ingredients"]), json.dumps(r)))
                    c.commit(); return redirect(url_for("recipe_detail", rid=cur.lastrowid))
                except AIError as e: flash(f"Could not generate a recipe: {e}", "error")
                except ValueError: flash("Cooking time and servings must be numbers.", "error")
        return render("ai_recipes.html", "ai", prefill=", ".join(session.get("confirmed", [])))

    @app.route("/recipes")
    def recipes():
        q, cu = request.args.get("q","").strip(), request.args.get("cuisine","")
        c = db(); sql, a = "SELECT * FROM recipes WHERE user_id IS NULL", []
        if q: sql += " AND (title LIKE ? OR data LIKE ?)"; a += [f"%{q}%"]*2
        if cu: sql += " AND cuisine=?"; a.append(cu)
        cuis = [r[0] for r in c.execute("SELECT DISTINCT cuisine FROM recipes WHERE user_id IS NULL")]
        return render("recipes.html", "catalogue", rows=c.execute(sql, a).fetchall(), cuisines=cuis, q=q, cu=cu)

    @app.route("/recipe/<int:rid>")
    def recipe_detail(rid):
        c = db(); row, r = get_recipe(c, rid)
        if row["user_id"] and "uid" not in session: return redirect(url_for("login"))
        vid = c.execute("SELECT * FROM recipe_videos WHERE recipe_id=? AND user_id=? ORDER BY id DESC LIMIT 1", (rid, session.get("uid"))).fetchone()
        return render("recipe_detail.html", row["theme"], row=row, r=r, vid=vid, n=nutrition_service.per_serving(r))

    def link_action(table, rid, msg):
        c = db(); get_recipe(c, rid)
        c.execute(f"INSERT OR IGNORE INTO {table}(user_id,recipe_id) VALUES(?,?)", (uid(), rid)); c.commit()
        flash(msg, "ok"); return redirect(url_for("recipe_detail", rid=rid))

    @app.post("/recipe/<int:rid>/save")
    @login_required
    def save_recipe(rid): return link_action("saved_recipes", rid, "Recipe saved.")
    @app.post("/recipe/<int:rid>/favourite")
    @login_required
    def add_fav(rid): return link_action("favourites", rid, "Added to favourites.")

    @app.post("/recipe/<int:rid>/shopping")
    @login_required
    def recipe_to_shopping(rid):
        c = db(); _, r = get_recipe(c, rid)
        for i in r["ingredients"]:
            c.execute("INSERT INTO shopping_list(user_id,item,quantity) VALUES(?,?,?)", (uid(), i["item"], f'{i.get("quantity","")} {i.get("unit","")}'.strip()))
        c.commit(); flash("Ingredients added to your shopping list.", "ok"); return redirect(url_for("shopping"))

    @app.post("/recipe/<int:rid>/plan")
    @login_required
    def plan_recipe(rid):
        c = db(); get_recipe(c, rid)
        d, s = request.form.get("date",""), request.form.get("slot","")
        try: date.fromisoformat(d)
        except ValueError: flash("Pick a valid date.", "error"); return redirect(url_for("recipe_detail", rid=rid))
        if s not in ("Breakfast","Lunch","Dinner","Snacks"): abort(400)
        c.execute("INSERT INTO meal_planner(user_id,recipe_id,plan_date,slot) VALUES(?,?,?,?)", (uid(), rid, d, s)); c.commit()
        flash("Added to planner.", "ok"); return redirect(url_for("planner"))

    @app.post("/recipe/<int:rid>/video")
    @login_required
    def make_video(rid):
        c = db(); row, r = get_recipe(c, rid)
        video_service.start(uid(), rid, r); flash("Video generation started. This can take several minutes and may fail depending on the model.", "ok")
        return redirect(url_for("recipe_detail", rid=rid))

    @app.get("/video/<int:vid>/status")
    @login_required
    def video_status(vid):
        v = db().execute("SELECT status,video_path,error FROM recipe_videos WHERE id=? AND user_id=?", (vid, uid())).fetchone()
        if not v: abort(404)
        return jsonify(status=v["status"], url=url_for("static", filename=f"videos/{v['video_path']}") if v["video_path"] else None, error=v["error"])

    @app.post("/recipe/<int:rid>/delete")
    @login_required
    def delete_saved(rid):
        c = db(); c.execute("DELETE FROM saved_recipes WHERE user_id=? AND recipe_id=?", (uid(), rid))
        c.commit()
        flash("Removed from saved recipes.", "ok"); return redirect(url_for("favourites", tab="saved"))

    @app.post("/favourite/<int:rid>/remove")
    @login_required
    def remove_fav(rid):
        c = db(); c.execute("DELETE FROM favourites WHERE user_id=? AND recipe_id=?", (uid(), rid)); c.commit()
        return redirect(url_for("favourites"))

    @app.route("/favourites")
    @login_required
    def favourites():
        tab = "saved" if request.args.get("tab") == "saved" else "fav"
        t = "saved_recipes" if tab == "saved" else "favourites"
        rows = db().execute(f"SELECT r.* FROM recipes r JOIN {t} x ON x.recipe_id=r.id WHERE x.user_id=?", (uid(),)).fetchall()
        return render("favourites.html", "favourites", rows=rows, tab=tab)

    @app.route("/planner", methods=["GET","POST"])
    @login_required
    def planner():
        c = db()
        try: start = date.fromisoformat(request.args.get("week", ""))
        except ValueError: start = date.today()
        start -= timedelta(days=start.weekday()); days = [start + timedelta(days=i) for i in range(7)]
        rows = c.execute("SELECT m.id,m.plan_date,m.slot,r.title,r.id rid FROM meal_planner m JOIN recipes r ON r.id=m.recipe_id "
                         "WHERE m.user_id=? AND m.plan_date BETWEEN ? AND ?", (uid(), days[0].isoformat(), days[-1].isoformat())).fetchall()
        return render("planner.html", "planner", days=days, rows=rows, start=start, prev=start-timedelta(7), nxt=start+timedelta(7))

    @app.post("/planner/<int:mid>/delete")
    @login_required
    def planner_delete(mid):
        c = db(); c.execute("DELETE FROM meal_planner WHERE id=? AND user_id=?", (mid, uid())); c.commit(); return redirect(url_for("planner"))

    @app.route("/nutrition")
    @login_required
    def nutrition():
        c = db(); day = request.args.get("date", date.today().isoformat())
        rows = c.execute("SELECT r.title,r.data,m.slot FROM meal_planner m JOIN recipes r ON r.id=m.recipe_id WHERE m.user_id=? AND m.plan_date=?", (uid(), day)).fetchall()
        meals = [(x["title"], x["slot"], nutrition_service.per_serving(json.loads(x["data"]))) for x in rows]
        keys = ["calories","protein_g","carbs_g","fat_g","fibre_g","sugar_g","sodium_mg"]
        total = {k: round(sum(m[2][k] or 0 for m in meals), 1) for k in keys}
        saved = c.execute("SELECT r.id,r.title,r.data FROM recipes r JOIN saved_recipes s ON s.recipe_id=r.id WHERE s.user_id=?", (uid(),)).fetchall()
        comp = [(s["id"], s["title"], nutrition_service.per_serving(json.loads(s["data"]))) for s in saved]
        return render("nutrition.html", "nutrition", day=day, meals=meals, total=total, comp=comp, keys=keys)

    @app.route("/shopping", methods=["GET","POST"])
    @login_required
    def shopping():
        c = db()
        if request.method == "POST":
            if item := request.form.get("item","").strip():
                c.execute("INSERT INTO shopping_list(user_id,item,quantity) VALUES(?,?,?)", (uid(), item[:100], request.form.get("quantity","")[:40])); c.commit()
            return redirect(url_for("shopping"))
        return render("shopping.html", "shopping", items=c.execute("SELECT * FROM shopping_list WHERE user_id=? ORDER BY purchased,id", (uid(),)).fetchall())

    @app.post("/shopping/<int:sid>/toggle")
    @login_required
    def shop_toggle(sid):
        c = db(); c.execute("UPDATE shopping_list SET purchased=1-purchased WHERE id=? AND user_id=?", (sid, uid())); c.commit(); return redirect(url_for("shopping"))
    @app.post("/shopping/<int:sid>/delete")
    @login_required
    def shop_delete(sid):
        c = db(); c.execute("DELETE FROM shopping_list WHERE id=? AND user_id=?", (sid, uid())); c.commit(); return redirect(url_for("shopping"))

    return app

if __name__ == "__main__":
    create_app().run(debug=os.getenv("FLASK_DEBUG") == "1")
