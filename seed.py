def R(name, cuisine, cat, theme, ing, steps, cal, p, c, f):
    return dict(name=name, description=f"A reliable {cuisine.lower()} {name.lower()}.", cuisine=cuisine, category=cat, prep_minutes=10,
      cook_minutes=20, total_minutes=30, servings=2, difficulty="Easy", ingredients=[dict(item=i, quantity=q, unit=u) for i,q,u in ing],
      steps=steps, equipment=["Pan","Knife","Chopping board"], temperature="Medium heat",
      nutrition=dict(calories=cal, protein_g=p, carbs_g=c, fat_g=f, fibre_g=6, sugar_g=7, sodium_mg=480), nutrition_is_estimate=True,
      allergens=["Check labels"], substitutions=["Swap vegetables for what you have."], tips=["Taste and adjust salt at the end."],
      storage="Refrigerate up to 2 days in a sealed container.", serving_suggestions="Serve hot."), theme
SEED = [
 R("Tomato Basil Pasta","Italian","Dinner","pasta",[("Spaghetti","200","g"),("Ripe tomatoes","400","g"),("Garlic","3","cloves"),("Basil","10","leaves"),("Olive oil","2","tbsp")],
   ["Boil 2 litres of salted water and cook 200 g spaghetti for 9-10 minutes until al dente; reserve 1/2 cup pasta water.","Warm 2 tbsp olive oil on medium heat, add 3 sliced garlic cloves and cook 45 seconds until fragrant but not brown.","Add 400 g chopped tomatoes, simmer 10 minutes on medium-low until the sauce thickens and clings to a spoon.","Toss drained pasta in the sauce for 1 minute, loosening with pasta water, then tear in basil and serve."],520,15,82,14),
 R("Vegetable Curry","Indian","Dinner","curry",[("Mixed vegetables","400","g"),("Onion","1","large"),("Curry powder","2","tsp"),("Coconut milk","200","ml")],
   ["Saute 1 diced onion in 1 tbsp oil over medium heat for 6 minutes until golden.","Stir in 2 tsp curry powder for 30 seconds until aromatic.","Add 400 g vegetables and 200 ml coconut milk; simmer covered 15 minutes until vegetables are tender when pierced.","Season with salt and serve with rice."],380,8,40,20),
 R("Garden Salad Bowl","Mediterranean","Lunch","salad",[("Mixed greens","100","g"),("Cucumber","1","")],
   ["Wash and dry 100 g greens thoroughly.","Slice 1 cucumber into thin half moons.","Toss with 1 tbsp olive oil and lemon juice, season, and serve immediately."],210,5,18,14),
 R("Margherita Pizza","Italian","Dinner","pizza",[("Pizza dough","300","g"),("Mozzarella","125","g"),("Tomato passata","100","ml")],
   ["Heat oven to 240C with a tray inside for 20 minutes.","Stretch 300 g dough to 30 cm and spread 100 ml passata, leaving a 2 cm rim.","Top with 125 g torn mozzarella and bake 8-10 minutes until the crust is golden and cheese bubbles.","Finish with basil and slice."],640,26,80,22),
 R("Chicken Biryani","Indian","Dinner","biryani",[("Basmati rice","250","g"),("Chicken","400","g"),("Biryani spices","2","tbsp"),("Yogurt","100","g")],
   ["Marinate 400 g chicken in 100 g yogurt and 2 tbsp spices for 30 minutes.","Parboil 250 g soaked rice 6 minutes until 70% cooked.","Layer chicken then rice in a heavy pot, seal and cook on low heat 25 minutes until steam is steady and rice is fluffy.","Rest 5 minutes, fluff and serve."],690,38,78,22),
 R("Oats and Fruit Breakfast Bowl","Global","Breakfast","default",[("Rolled oats","60","g"),("Milk or plant milk","250","ml"),("Banana","1","")],
   ["Simmer 60 g oats with 250 ml milk on low heat for 5 minutes, stirring until creamy.","Top with 1 sliced banana and serve warm."],330,11,56,7),
]
def seed(db):
    if db.execute("SELECT COUNT(*) FROM recipes WHERE user_id IS NULL").fetchone()[0]: return
    import json
    for (d, theme) in SEED:
        db.execute("INSERT INTO recipes(user_id,title,cuisine,category,theme,data,source) VALUES(NULL,?,?,?,?,?,'catalogue')",
                   (d["name"], d["cuisine"], d["category"], theme, json.dumps(d)))
    db.commit()
