"""Cafe & Bakery starter catalog: 100 coffee, tea, bake and brunch items."""

from __future__ import annotations

from app.core.menu_spec import TemplateCategory, group, item, option
from app.models import SelectionType

M = "Milk Choice"
S = "Syrup & Shots"
P = "Spice Level"
Z = "Size"
K = "Bakery Extras"
W = "Sandwich Add-ons"

GROUPS = (
    group(
        M,
        SelectionType.SINGLE,
        (
            option("Whole Milk", default=True),
            option("Oat Milk", "50.00"),
            option("Almond Milk", "60.00"),
            option("Lactose-Free Milk", "50.00"),
            option("Soy Milk", "50.00"),
        ),
    ),
    group(
        S,
        SelectionType.MULTI,
        (
            option("Vanilla Syrup", "40.00"),
            option("Caramel Syrup", "40.00"),
            option("Hazelnut Syrup", "40.00"),
            option("Extra Espresso Shot", "70.00"),
        ),
        max_selections=3,
    ),
    group(
        Z,
        SelectionType.SINGLE,
        (
            option("Small", default=True),
            option("Medium", "40.00"),
            option("Large", "70.00"),
        ),
    ),
    group(
        K,
        SelectionType.MULTI,
        (
            option("Butter", "30.00"),
            option("Jam", "30.00"),
            option("Warm It Up"),
            option("Gift Box", "80.00"),
        ),
        max_selections=2,
    ),
    group(
        P,
        SelectionType.SINGLE,
        (
            option("Mild", default=True),
            option("Medium"),
            option("Hot"),
        ),
    ),
    group(
        W,
        SelectionType.MULTI,
        (
            option("Extra Cheese", "60.00"),
            option("Extra Egg", "50.00"),
            option("Avocado", "90.00"),
            option("Add Chicken", "120.00"),
        ),
        max_selections=3,
    ),
)

CATEGORIES = (
    TemplateCategory("Espresso Bar", (
        item("Espresso", "150.00", "Double shot, 30 ml, house blend", "espresso", tags=("VEGAN", "GLUTEN_FREE", "DIABETIC_FRIENDLY"), groups=(S,)),
        item("Doppio", "190.00", "Two ristretto shots, thicker body", "espresso", tags=("VEGAN", "GLUTEN_FREE"), groups=(S,)),
        item("Americano", "180.00", "Double espresso with hot water", "espresso", tags=("VEGAN", "GLUTEN_FREE", "LOW_SUGAR"), groups=(S,)),
        item("Long Black", "190.00", "Hot water first, then a double shot", "espresso", tags=("VEGAN", "GLUTEN_FREE"), groups=(S,)),
        item("Cappuccino", "220.00", "Espresso, steamed milk, deep foam cap", "cappuccino", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(M, S)),
        item("Cafe Latte", "230.00", "Espresso with silky steamed milk", "latte", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(M, S)),
        item("Flat White", "240.00", "Ristretto base, thin microfoam", "latte", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(M, S)),
        item("Macchiato", "210.00", "Espresso marked with a spoon of foam", "espresso", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(M, S)),
        item("Cortado", "220.00", "Equal parts espresso and warm milk", "espresso", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(M, S)),
        item("Cafe Mocha", "260.00", "Espresso, chocolate and steamed milk", "cappuccino", tags=("VEGETARIAN",), allergens=("milk",), groups=(M, S)),
        item("Affogato", "240.00", "Vanilla ice cream drowned in espresso", "espresso", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",)),
        item("Ristretto", "170.00", "Short, intense 20 ml shot", "espresso", tags=("VEGAN", "GLUTEN_FREE"), groups=(S,)),
        item("Honey Latte", "260.00", "Latte sweetened with local honey", "latte", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(M, S)),
        item("Vanilla Latte", "260.00", "Latte with vanilla bean syrup", "latte", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(M, S)),
    )),
    TemplateCategory("Iced Coffee", (
        item("Iced Americano", "200.00", "Double shot over ice and cold water", "iced-coffee", tags=("VEGAN", "GLUTEN_FREE", "LOW_SUGAR"), groups=(S, Z)),
        item("Iced Latte", "260.00", "Espresso, cold milk and ice", "iced-coffee", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(M, S, Z)),
        item("Cold Brew", "280.00", "Eighteen-hour steep, served black", "cold-brew", tags=("VEGAN", "GLUTEN_FREE", "LOW_SUGAR"), groups=(S, Z)),
        item("Iced Mocha", "300.00", "Cold brew, chocolate and milk", "cold-brew", tags=("VEGETARIAN",), allergens=("milk",), groups=(M, S, Z)),
        item("Mocha Frappe", "320.00", "Blended coffee, chocolate, cream", "frappe", tags=("VEGETARIAN",), allergens=("milk",), groups=(M, S, Z)),
        item("Caramel Frappe", "320.00", "Blended coffee, caramel and whipped cream", "frappe", tags=("VEGETARIAN",), allergens=("milk",), groups=(M, S, Z)),
        item("Iced Spanish Latte", "290.00", "Espresso, condensed milk and ice", "iced-coffee", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(S, Z)),
        item("Nitro Cold Brew", "320.00", "Nitrogen-poured cold brew, creamy head", "cold-brew", tags=("VEGAN", "GLUTEN_FREE"), groups=(S, Z)),
        item("Iced Matcha Latte", "300.00", "Stone-ground matcha, milk and ice", "iced-drink", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(M, Z)),
        item("Espresso Tonic", "280.00", "Double shot, tonic water and orange peel", "iced-drink", tags=("VEGAN", "GLUTEN_FREE"), groups=(Z,)),
    )),
    TemplateCategory("Tea & Hot Chocolate", (
        item("Masala Chiya", "90.00", "Cardamom, ginger and clove with milk", "masala-tea", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(M, Z)),
        item("Green Tea", "110.00", "Loose-leaf green tea, refillable pot", "masala-tea", tags=("VEGAN", "GLUTEN_FREE", "LOW_SUGAR"), groups=(Z,)),
        item("Lemon Honey Tea", "130.00", "Black tea with lemon and honey", "masala-tea", tags=("VEGETARIAN", "GLUTEN_FREE"), groups=(Z,)),
        item("Earl Grey", "120.00", "Bergamot black tea, pot for one", "masala-tea", tags=("VEGAN", "GLUTEN_FREE"), groups=(M, Z)),
        item("Chamomile Tea", "120.00", "Caffeine-free chamomile flowers", "masala-tea", tags=("VEGAN", "GLUTEN_FREE", "LOW_SUGAR"), groups=(Z,)),
        item("Peppermint Tea", "120.00", "Fresh mint leaves, caffeine-free", "masala-tea", tags=("VEGAN", "GLUTEN_FREE"), groups=(Z,)),
        item("Oolong Tea", "140.00", "Lightly oxidised oolong, floral finish", "masala-tea", tags=("VEGAN", "GLUTEN_FREE"), groups=(Z,)),
        item("Chai Latte", "200.00", "Spiced tea concentrate with steamed milk", "masala-tea", tags=("VEGETARIAN",), allergens=("milk",), groups=(M, Z)),
        item("Hot Chocolate", "220.00", "Dark chocolate, steamed milk, cocoa dust", "cappuccino", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(M, S, Z)),
        item("White Hot Chocolate", "230.00", "White chocolate, milk and vanilla", "cappuccino", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(M, S, Z)),
    )),
    TemplateCategory("Cold Drinks & Smoothies", (
        item("Berry Smoothie", "280.00", "Mixed berries, yogurt and honey", "smoothie", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(Z,)),
        item("Mango Smoothie", "260.00", "Mango, yogurt and a squeeze of lime", "smoothie", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(Z,)),
        item("Banana Date Smoothie", "270.00", "Banana, dates and milk, no added sugar", "smoothie", tags=("VEGETARIAN", "GLUTEN_FREE", "LOW_SUGAR"), allergens=("milk",), groups=(M, Z)),
        item("Fresh Lemonade", "160.00", "Lemon, mint and soda", "iced-drink", tags=("VEGAN", "GLUTEN_FREE", "DIABETIC_FRIENDLY"), groups=(Z,)),
        item("Peach Iced Tea", "180.00", "Black tea, peach and lemon", "iced-drink", tags=("VEGAN", "GLUTEN_FREE"), groups=(Z,)),
        item("Green Apple Soda", "180.00", "Apple syrup, lime and soda", "iced-drink", tags=("VEGAN", "GLUTEN_FREE"), groups=(Z,)),
        item("Orange Juice", "200.00", "Freshly squeezed, no sugar", "iced-drink", tags=("VEGAN", "GLUTEN_FREE", "LOW_SUGAR"), groups=(Z,)),
        item("Watermelon Juice", "190.00", "Chilled watermelon with a pinch of salt", "iced-drink", tags=("VEGAN", "GLUTEN_FREE", "LOW_SUGAR"), groups=(Z,)),
    )),
    TemplateCategory("Croissants & Pastries", (
        item("Butter Croissant", "180.00", "Laminated 27-layer butter croissant", "croissant", tags=("VEGETARIAN",), allergens=("gluten", "milk"), groups=(K,)),
        item("Chocolate Croissant", "220.00", "Croissant filled with dark chocolate", "chocolate-croissant", tags=("VEGETARIAN",), allergens=("gluten", "milk", "soy"), groups=(K,)),
        item("Almond Croissant", "240.00", "Frangipane filling and flaked almonds", "croissant", tags=("VEGETARIAN",), allergens=("gluten", "milk", "nuts", "egg"), groups=(K,)),
        item("Cheese Croissant", "230.00", "Gruyere and cheddar baked into the layers", "croissant", tags=("VEGETARIAN",), allergens=("gluten", "milk"), groups=(K,)),
        item("Pain au Raisin", "200.00", "Vanilla custard and raisins", "croissant", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg"), groups=(K,)),
        item("Cinnamon Roll", "200.00", "Cinnamon sugar and cream cheese icing", "cinnamon-roll", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg"), groups=(K,)),
        item("Danish Pastry", "210.00", "Seasonal fruit and vanilla custard", "croissant", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg"), groups=(K,)),
        item("Apple Turnover", "190.00", "Spiced apple in puff pastry", "croissant", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg"), groups=(K,)),
        item("Palmier", "120.00", "Caramelised puff pastry hearts", "croissant", tags=("VEGETARIAN",), allergens=("gluten", "milk"), groups=(K,)),
        item("Chocolate Eclair", "180.00", "Choux, pastry cream and chocolate glaze", "chocolate-croissant", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg")),
        item("Cream Puff", "150.00", "Choux bun with vanilla cream", "croissant", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg")),
        item("Blueberry Muffin", "160.00", "Soft muffin with a crumb top", "cinnamon-roll", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg")),
    )),
    TemplateCategory("Cakes & Slices", (
        item("Blueberry Cheesecake", "320.00", "Baked cheesecake with blueberry compote", "cheesecake", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg"), groups=(K,)),
        item("New York Cheesecake", "330.00", "Dense vanilla cheesecake, biscuit base", "cheesecake", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg"), groups=(K,)),
        item("Carrot Cake", "280.00", "Walnut sponge and cream cheese frosting", "cake", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg", "nuts"), groups=(K,)),
        item("Red Velvet Cake", "300.00", "Cocoa sponge with cream cheese frosting", "cake", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg"), groups=(K,)),
        item("Chocolate Fudge Cake", "300.00", "Dark chocolate sponge and ganache", "cake", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg"), groups=(K,)),
        item("Tiramisu", "340.00", "Coffee-soaked sponge and mascarpone", "cake", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg"), groups=(K,)),
        item("Lemon Tart", "260.00", "Sharp lemon curd in a shortcrust shell", "cake", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg")),
        item("Opera Cake", "360.00", "Almond sponge, coffee and chocolate", "cake", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg", "nuts")),
        item("Banana Bread Slice", "220.00", "Toasted slice with butter", "cake", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg", "nuts"), groups=(K,)),
        item("Coffee Walnut Cake", "290.00", "Espresso sponge and walnuts", "cake", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg", "nuts"), groups=(K,)),
        item("Mango Mousse", "260.00", "Chilled mango mousse, no flour", "juju-dhau", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",)),
        item("Black Forest Slice", "300.00", "Cherry, chocolate sponge and cream", "cake", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg"), groups=(K,)),
    )),
    TemplateCategory("Cookies & Brownies", (
        item("Chocolate Chip Cookie", "110.00", "Soft centre, dark chocolate chips", "cookie", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg")),
        item("Double Chocolate Cookie", "130.00", "Cocoa dough and chocolate chunks", "cookie", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg")),
        item("Oatmeal Raisin Cookie", "110.00", "Rolled oats, raisins and cinnamon", "cookie", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg")),
        item("Macadamia Cookie", "140.00", "White chocolate and macadamia nuts", "cookie", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg", "nuts")),
        item("Fudge Brownie", "180.00", "Dense cocoa brownie", "brownie", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg")),
        item("Blondie", "180.00", "Brown sugar and white chocolate", "brownie", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg")),
        item("Walnut Brownie", "200.00", "Brownie with toasted walnuts", "brownie", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg", "nuts")),
        item("Vegan Brownie", "190.00", "Cocoa, oat flour and coconut oil", "brownie", tags=("VEGAN", "VEGETARIAN"), allergens=("gluten", "nuts")),
    )),
    TemplateCategory("Sandwiches & Toasties", (
        item("Grilled Cheese", "260.00", "Sourdough, cheddar and mozzarella", "toastie", tags=("VEGETARIAN",), allergens=("gluten", "milk"), groups=(W,)),
        item("Chicken Club Sandwich", "340.00", "Roast chicken, egg, lettuce and tomato", "sandwich", tags=("NON_VEG",), allergens=("gluten", "egg", "milk"), groups=(W,)),
        item("Veg Panini", "280.00", "Grilled vegetables, pesto and cheese", "toastie", tags=("VEGETARIAN",), allergens=("gluten", "milk", "nuts"), groups=(W,)),
        item("Tuna Melt", "320.00", "Tuna, sweetcorn and melted cheese", "toastie", tags=("NON_VEG",), allergens=("gluten", "milk", "fish"), groups=(W,)),
        item("BLT Sandwich", "300.00", "Buff bacon, lettuce and tomato", "sandwich", tags=("NON_VEG",), allergens=("gluten", "milk"), groups=(W,)),
        item("Chicken Pesto Panini", "340.00", "Chicken, mozzarella and basil pesto", "toastie", tags=("NON_VEG",), allergens=("gluten", "milk", "nuts"), groups=(W,)),
        item("Egg Mayo Sandwich", "240.00", "Free-range egg and light mayo", "sandwich", tags=("VEGETARIAN",), allergens=("gluten", "egg", "milk"), groups=(W,)),
        item("Avocado Toast", "300.00", "Sourdough, smashed avocado and chilli", "brunch", tags=("VEGETARIAN", "VEGAN", "SPICY"), allergens=("gluten",), groups=(W, P), spice=True),
        item("Hummus Veggie Sandwich", "260.00", "Hummus, cucumber, carrot and greens", "sandwich", tags=("VEGETARIAN", "VEGAN"), allergens=("gluten", "sesame"), groups=(W,)),
        item("Cheese & Tomato Toastie", "240.00", "Cheddar, tomato and oregano", "toastie", tags=("VEGETARIAN",), allergens=("gluten", "milk"), groups=(W,)),
    )),
    TemplateCategory("Breakfast & Brunch", (
        item("Full Breakfast", "480.00", "Eggs, sausage, beans, toast and tomato", "brunch", tags=("NON_VEG",), allergens=("gluten", "egg", "milk")),
        item("Avocado Egg Toast", "340.00", "Sourdough, avocado, poached egg, chilli", "brunch", tags=("VEGETARIAN", "SPICY"), allergens=("gluten", "egg"), groups=(W, P), spice=True),
        item("Shakshuka", "380.00", "Eggs baked in spiced tomato sauce", "brunch", tags=("VEGETARIAN", "SPICY"), allergens=("egg", "milk"), groups=(W, P), spice=True),
        item("Pancake Stack", "320.00", "Three pancakes, butter and maple syrup", "brunch", tags=("VEGETARIAN",), allergens=("gluten", "egg", "milk")),
        item("French Toast", "300.00", "Brioche, egg and cinnamon sugar", "brunch", tags=("VEGETARIAN",), allergens=("gluten", "egg", "milk")),
        item("Granola Bowl", "280.00", "House granola, yogurt and fruit", "brunch", tags=("VEGETARIAN",), allergens=("gluten", "milk", "nuts"), groups=(M,)),
        item("Fruit & Yogurt", "240.00", "Seasonal fruit with thick yogurt", "brunch", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(M,)),
        item("Mushroom Omelette", "320.00", "Three eggs, mushroom and cheese", "brunch", tags=("VEGETARIAN",), allergens=("egg", "milk"), groups=(W,)),
        item("Eggs Benedict", "420.00", "Poached eggs, ham and hollandaise", "brunch", tags=("NON_VEG",), allergens=("gluten", "egg", "milk")),
        item("Breakfast Burrito", "360.00", "Egg, sausage, cheese and salsa wrap", "brunch", tags=("NON_VEG", "SPICY"), allergens=("gluten", "egg", "milk"), groups=(P,), spice=True),
    )),
    TemplateCategory("Breads & Takeaway Bakes", (
        item("Sourdough Loaf", "320.00", "Naturally leavened, dark crust", "sourdough", tags=("VEGETARIAN", "VEGAN"), allergens=("gluten",)),
        item("Multigrain Loaf", "280.00", "Whole wheat, oats and seeds", "sourdough", tags=("VEGETARIAN", "VEGAN"), allergens=("gluten", "sesame")),
        item("Baguette", "180.00", "Crisp crust, soft crumb", "sourdough", tags=("VEGETARIAN", "VEGAN"), allergens=("gluten",)),
        item("Focaccia", "260.00", "Olive oil, rosemary and sea salt", "sourdough", tags=("VEGETARIAN", "VEGAN"), allergens=("gluten",)),
        item("Bagel (2 pc)", "200.00", "Chewy sesame bagels, ready to toast", "sourdough", tags=("VEGETARIAN", "VEGAN"), allergens=("gluten", "sesame")),
        item("Banana Bread Loaf", "450.00", "Whole loaf with walnuts", "cake", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg", "nuts")),
    )),
)

assert sum(len(categories.items) for categories in CATEGORIES) == 100
