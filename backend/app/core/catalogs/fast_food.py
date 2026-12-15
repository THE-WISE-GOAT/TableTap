"""Fast Food starter catalog: 100 items across burgers, sides, drinks and desserts."""

from __future__ import annotations

from app.core.menu_spec import TemplateCategory, group, item, option
from app.models import SelectionType

B = "Burger Add-ons"
C = "Combo Upgrades"
S = "Shake Add-ons"
Z = "Size"
P = "Spice Level"

GROUPS = (
    group(
        B,
        SelectionType.MULTI,
        (
            option("Extra Cheese", "60.00"),
            option("Extra Patty", "120.00"),
            option("Extra Egg", "50.00"),
            option("Jalapeno", "40.00"),
            option("No Onion"),
        ),
        max_selections=4,
    ),
    group(
        C,
        SelectionType.MULTI,
        (
            option("Make It a Combo (fries + drink)", "180.00"),
            option("Large Fries", "80.00"),
            option("Extra Dip", "30.00"),
        ),
        max_selections=2,
    ),
    group(
        S,
        SelectionType.MULTI,
        (
            option("Whipped Cream", "40.00"),
            option("Extra Chocolate", "50.00"),
            option("No Added Sugar"),
        ),
        max_selections=2,
    ),
    group(
        Z,
        SelectionType.SINGLE,
        (option("Regular", default=True), option("Large", "70.00")),
    ),
    group(
        P,
        SelectionType.SINGLE,
        (
            option("Mild", default=True),
            option("Medium"),
            option("Hot"),
            option("Extra Hot"),
        ),
    ),
)

CATEGORIES = (
    TemplateCategory("Burgers", (
        item("Classic Chicken Burger", "320.00", "Crispy chicken, lettuce, house mayo, sesame bun", "burger-classic", tags=("NON_VEG", "NUT_FREE"), allergens=("gluten", "egg", "sesame"), groups=(B, C, P), spice=True, name_ne="क्लासिक चिकन बर्गर"),
        item("Beef Cheese Burger", "420.00", "Beef patty, cheddar, pickles, mustard and ketchup", "burger-cheese", tags=("NON_VEG",), allergens=("gluten", "milk", "mustard"), groups=(B, C, P), spice=True, name_ne="बिफ चिज बर्गर"),
        item("Veggie Burger", "280.00", "Spiced potato and pea patty, slaw, vegan mayo", "burger-veg", tags=("VEGETARIAN", "VEGAN"), allergens=("gluten",), groups=(B, C, P), spice=True, name_ne="भेज बर्गर"),
        item("Spicy Crunch Burger", "360.00", "Chilli chicken, crunchy slaw, jalapeno mayo", "burger-classic", tags=("NON_VEG", "SPICY"), allergens=("gluten", "egg"), groups=(B, C, P), spice=True, name_ne="स्पाइसी क्रन्च बर्गर"),
        item("Double Cheese Burger", "480.00", "Two beef patties, double cheddar, onion and sauce", "burger-cheese", tags=("NON_VEG",), allergens=("gluten", "milk", "mustard"), groups=(B, C, P), spice=True),
        item("Grilled Chicken Burger", "380.00", "Grilled breast, tomato, lettuce and garlic aioli", "burger-classic", tags=("NON_VEG", "LOW_SUGAR"), allergens=("gluten", "egg"), groups=(B, C, P), spice=True),
        item("Zinger Burger", "340.00", "Buttermilk-fried chicken, lettuce and hot mayo", "burger-classic", tags=("NON_VEG", "SPICY"), allergens=("gluten", "milk", "egg"), groups=(B, C, P), spice=True),
        item("Mushroom Swiss Burger", "440.00", "Beef patty, sauteed mushrooms and swiss cheese", "burger-cheese", tags=("NON_VEG",), allergens=("gluten", "milk"), groups=(B, C, P), spice=True),
        item("Egg Cheese Burger", "300.00", "Veg patty, fried egg, cheese and chilli mayo", "burger-classic", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg"), groups=(B, C, P), spice=True),
        item("Paneer Tikka Burger", "320.00", "Tandoori paneer, onion, mint chutney and cheese", "burger-veg", tags=("VEGETARIAN",), allergens=("gluten", "milk"), groups=(B, C, P), spice=True),
        item("BBQ Bacon Burger", "460.00", "Buff bacon, beef patty, BBQ sauce and cheddar", "burger-cheese", tags=("NON_VEG",), allergens=("gluten", "milk", "mustard"), groups=(B, C, P), spice=True),
        item("Mexican Jalapeno Burger", "390.00", "Chicken patty, jalapeno, salsa and pepper jack", "burger-classic", tags=("NON_VEG", "SPICY"), allergens=("gluten", "milk"), groups=(B, C, P), spice=True),
        item("Aloo Tikki Burger", "220.00", "Spiced potato tikki, mint chutney and onion", "burger-veg", tags=("VEGETARIAN", "VEGAN"), allergens=("gluten",), groups=(B, C, P), spice=True),
        item("Crispy Fish Burger", "400.00", "Battered river fish, tartar sauce and slaw", "burger-classic", tags=("NON_VEG",), allergens=("gluten", "fish", "egg"), groups=(B, C, P), spice=True),
        item("Chicken Cheese Burst Burger", "450.00", "Chicken patty with a molten cheese core", "burger-cheese", tags=("NON_VEG",), allergens=("gluten", "milk", "egg"), groups=(B, C, P), spice=True),
        item("Vegan Black Bean Burger", "330.00", "Black bean patty, avocado mash and vegan mayo", "burger-veg", tags=("VEGAN", "VEGETARIAN", "NUT_FREE"), allergens=("gluten",), groups=(B, C, P), spice=True),
    )),
    TemplateCategory("Fried Chicken & Wings", (
        item("Crispy Chicken (2 pc)", "300.00", "Two pieces, seasoned flour, fried to order", "fried-chicken", tags=("NON_VEG",), allergens=("gluten", "milk"), groups=(C,)),
        item("Chicken Popcorn", "240.00", "Bite-size fried chicken with a pepper dip", "popcorn-chicken", tags=("NON_VEG",), allergens=("gluten", "milk"), groups=(C,)),
        item("BBQ Chicken Wings (6 pc)", "380.00", "Sticky BBQ glaze, sesame and spring onion", "fried-chicken", tags=("NON_VEG",), allergens=("gluten", "sesame"), groups=(C,)),
        item("Spicy Wings (6 pc)", "390.00", "Hot chilli butter glaze and lime", "fried-chicken", tags=("NON_VEG", "SPICY"), allergens=("gluten", "milk"), groups=(C, P), spice=True),
        item("Chicken Strips (4 pc)", "320.00", "Crumb-fried strips with honey mustard", "fried-chicken", tags=("NON_VEG",), allergens=("gluten", "egg", "mustard"), groups=(C,)),
        item("Hot & Honey Wings (6 pc)", "400.00", "Sweet heat glaze with toasted sesame", "fried-chicken", tags=("NON_VEG", "SPICY"), allergens=("gluten", "sesame"), groups=(C, P), spice=True),
        item("Chicken Nuggets (8 pc)", "260.00", "Eight nuggets with ketchup and mayo", "popcorn-chicken", tags=("NON_VEG",), allergens=("gluten", "egg"), groups=(C,)),
        item("Fried Chicken Bucket (8 pc)", "1100.00", "Eight pieces, two dips, feeds three to four", "fried-chicken", tags=("NON_VEG",), allergens=("gluten", "milk"), groups=(C,)),
        item("Peri Peri Wings (6 pc)", "410.00", "Peri peri rub, charred and tossed", "fried-chicken", tags=("NON_VEG", "SPICY"), allergens=("gluten",), groups=(C, P), spice=True),
        item("Chicken Lollipop (4 pc)", "350.00", "Frenched wings, chilli garlic glaze", "fried-chicken", tags=("NON_VEG", "SPICY"), allergens=("gluten", "soy"), groups=(C, P), spice=True),
        item("Garlic Butter Wings (6 pc)", "420.00", "Garlic butter, parsley and cracked pepper", "fried-chicken", tags=("NON_VEG",), allergens=("gluten", "milk"), groups=(C,)),
        item("Chicken Cheese Balls (6 pc)", "300.00", "Minced chicken and mozzarella, crumb fried", "popcorn-chicken", tags=("NON_VEG",), allergens=("gluten", "milk", "egg"), groups=(C,)),
    )),
    TemplateCategory("Fries & Sides", (
        item("Masala Fries", "180.00", "Crisp fries tossed with timur and chilli masala", "fries", tags=("VEGETARIAN", "VEGAN", "GLUTEN_FREE"), groups=(Z,)),
        item("Cheese Loaded Fries", "260.00", "Fries with cheese sauce and spring onion", "loaded-fries", tags=("VEGETARIAN",), allergens=("milk",), groups=(Z,)),
        item("Peri Peri Fries", "200.00", "Peri peri spice and a lemon wedge", "fries", tags=("VEGETARIAN", "VEGAN", "SPICY"), groups=(Z, P), spice=True),
        item("Chicken Loaded Fries", "320.00", "Fries, shredded chicken, cheese and jalapeno", "loaded-fries", tags=("NON_VEG",), allergens=("milk",), groups=(Z,)),
        item("Onion Rings", "200.00", "Six battered rings with a dip", "fries", tags=("VEGETARIAN",), allergens=("gluten",), groups=(Z,)),
        item("Potato Wedges", "190.00", "Skin-on wedges with paprika salt", "fries", tags=("VEGETARIAN", "VEGAN", "GLUTEN_FREE"), groups=(Z,)),
        item("Coleslaw", "120.00", "Cabbage, carrot and a light mayo dressing", "fries", tags=("VEGETARIAN",), allergens=("egg", "mustard")),
        item("Garlic Bread (4 pc)", "180.00", "Toasted baguette with garlic butter", "pizza", tags=("VEGETARIAN",), allergens=("gluten", "milk"), groups=(Z,)),
        item("Mozzarella Sticks", "280.00", "Six crumb-fried cheese sticks with marinara", "loaded-fries", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg")),
        item("Chicken Nachos", "380.00", "Corn chips, chicken, cheese, salsa and sour cream", "loaded-fries", tags=("NON_VEG", "SPICY"), allergens=("milk",), groups=(P,), spice=True),
        item("Veg Nachos", "300.00", "Corn chips, beans, cheese, salsa and jalapeno", "loaded-fries", tags=("VEGETARIAN", "SPICY"), allergens=("milk",), groups=(P,), spice=True),
        item("Cheese Garlic Bread", "240.00", "Garlic bread topped with mozzarella", "pizza", tags=("VEGETARIAN",), allergens=("gluten", "milk"), groups=(Z,)),
    )),
    TemplateCategory("Wraps & Rolls", (
        item("Chicken Shawarma Wrap", "300.00", "Grilled chicken, garlic sauce, pickles, flatbread", "wrap-chicken", tags=("NON_VEG",), allergens=("gluten", "milk"), groups=(C,)),
        item("Paneer Tikka Wrap", "280.00", "Tandoori paneer, onion and mint chutney", "wrap-veg", tags=("VEGETARIAN",), allergens=("gluten", "milk"), groups=(C,)),
        item("Egg Roll", "180.00", "Egg, cabbage and chilli sauce in a paratha", "wrap-veg", tags=("VEGETARIAN",), allergens=("gluten", "egg"), groups=(C,)),
        item("Chicken Egg Roll", "240.00", "Chicken, egg and salad in a flaky paratha", "wrap-chicken", tags=("NON_VEG",), allergens=("gluten", "egg"), groups=(C,)),
        item("Veg Falafel Wrap", "260.00", "Falafel, hummus, salad and pickled onion", "wrap-veg", tags=("VEGETARIAN", "VEGAN", "NUT_FREE"), allergens=("gluten", "sesame"), groups=(C,)),
        item("Spicy Chicken Wrap", "320.00", "Chilli chicken, slaw and hot sauce", "wrap-chicken", tags=("NON_VEG", "SPICY"), allergens=("gluten", "egg"), groups=(C, P), spice=True),
        item("Buff Sekuwa Wrap", "360.00", "Smoked buff, timur, onion and achar", "wrap-chicken", tags=("NON_VEG", "SPICY"), allergens=("gluten", "mustard"), groups=(C, P), spice=True),
        item("Cheese Chicken Wrap", "340.00", "Chicken, cheese sauce and crunchy veg", "wrap-chicken", tags=("NON_VEG",), allergens=("gluten", "milk"), groups=(C,)),
        item("Aloo Paratha Roll", "200.00", "Spiced potato paratha with curd and pickle", "wrap-veg", tags=("VEGETARIAN",), allergens=("gluten", "milk"), groups=(C,)),
        item("Grilled Veg Wrap", "240.00", "Grilled peppers, zucchini and hummus", "wrap-veg", tags=("VEGETARIAN", "VEGAN"), allergens=("gluten", "sesame"), groups=(C,)),
    )),
    TemplateCategory("Momo Combos", (
        item("Steam Chicken Momo", "220.00", "Ten hand-pleated momos with sesame achar", "momo-steam", tags=("NON_VEG",), allergens=("gluten", "sesame", "soy"), groups=(C, P), spice=True),
        item("Fried Chicken Momo", "260.00", "Ten fried momos with tomato achar", "momo-steam", tags=("NON_VEG",), allergens=("gluten", "sesame"), groups=(C, P), spice=True),
        item("Chilli Chicken Momo", "280.00", "Momo tossed in sweet-hot chilli sauce", "momo-chilli", tags=("NON_VEG", "SPICY"), allergens=("gluten", "soy"), groups=(C, P), spice=True),
        item("Jhol Chicken Momo", "260.00", "Momo in a warm sesame-tomato jhol", "momo-chilli", tags=("NON_VEG", "SPICY"), allergens=("gluten", "sesame"), groups=(C, P), spice=True),
        item("Steam Veg Momo", "190.00", "Cabbage, carrot and spring onion, no dairy", "momo-steam", tags=("VEGAN", "VEGETARIAN", "NUT_FREE"), allergens=("gluten", "soy"), groups=(C, P), spice=True),
        item("Chilli Veg Momo", "240.00", "Veg momo in a tangy chilli glaze", "momo-chilli", tags=("VEGAN", "VEGETARIAN", "SPICY"), allergens=("gluten", "soy"), groups=(C, P), spice=True),
        item("Buff Steam Momo", "240.00", "Ten buff momos with timur achar", "momo-steam", tags=("NON_VEG",), allergens=("gluten", "mustard"), groups=(C, P), spice=True),
        item("Momo Combo", "340.00", "Ten chicken momos, achar and a soft drink", "momo-steam", tags=("NON_VEG",), allergens=("gluten", "sesame"), groups=(C, P), spice=True),
        item("Kothey Momo", "270.00", "Pan-fried momo, crisp base, juicy filling", "momo-steam", tags=("NON_VEG",), allergens=("gluten", "sesame"), groups=(C, P), spice=True),
        item("C Momo (Cheese)", "300.00", "Cheese-stuffed chicken momo with chilli sauce", "momo-chilli", tags=("NON_VEG", "SPICY"), allergens=("gluten", "milk", "soy"), groups=(C, P), spice=True),
    )),
    TemplateCategory("Pizza & Sandwiches", (
        item("Chicken Pizza (8 inch)", "550.00", "Chicken, onion, capsicum and mozzarella", "pizza", tags=("NON_VEG",), allergens=("gluten", "milk"), groups=(Z,)),
        item("Margherita Pizza (8 inch)", "420.00", "Tomato sauce, mozzarella and basil", "pizza", tags=("VEGETARIAN",), allergens=("gluten", "milk"), groups=(Z,)),
        item("Pepperoni Pizza (8 inch)", "620.00", "Buff pepperoni, mozzarella and oregano", "pizza", tags=("NON_VEG",), allergens=("gluten", "milk"), groups=(Z,)),
        item("Veg Club Sandwich", "280.00", "Cucumber, tomato, cheese and mint mayo", "sandwich", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg"), groups=(C,)),
        item("Chicken Club Sandwich", "340.00", "Roast chicken, egg, lettuce and tomato", "sandwich", tags=("NON_VEG",), allergens=("gluten", "egg", "milk"), groups=(C,)),
        item("Grilled Cheese Sandwich", "240.00", "Cheddar and mozzarella, pressed hot", "sandwich", tags=("VEGETARIAN",), allergens=("gluten", "milk"), groups=(C,)),
        item("Chicken Sub (6 inch)", "320.00", "Chicken, lettuce, cheese and garlic sauce", "sandwich", tags=("NON_VEG",), allergens=("gluten", "milk"), groups=(C,)),
        item("Veg Sub (6 inch)", "260.00", "Salad, cheese and herb mayo", "sandwich", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg"), groups=(C,)),
    )),
    TemplateCategory("Shakes & Cold Drinks", (
        item("Chocolate Shake", "260.00", "Thick chocolate shake with ice cream", "shake", tags=("VEGETARIAN",), allergens=("milk",), groups=(S, Z)),
        item("Vanilla Shake", "240.00", "Classic vanilla shake, blended to order", "shake", tags=("VEGETARIAN",), allergens=("milk",), groups=(S, Z)),
        item("Strawberry Shake", "260.00", "Strawberry puree, milk and ice cream", "shake", tags=("VEGETARIAN",), allergens=("milk",), groups=(S, Z)),
        item("Oreo Shake", "290.00", "Crushed cookies, vanilla ice cream and milk", "shake", tags=("VEGETARIAN",), allergens=("gluten", "milk"), groups=(S, Z)),
        item("Mango Shake", "250.00", "Seasonal mango, milk and a little sugar", "shake", tags=("VEGETARIAN",), allergens=("milk",), groups=(S, Z)),
        item("Cold Coffee", "220.00", "Iced coffee with milk and light sweetener", "iced-coffee", tags=("VEGETARIAN",), allergens=("milk",), groups=(S, Z)),
        item("Iced Latte", "240.00", "Double espresso, cold milk and ice", "iced-coffee", tags=("VEGETARIAN",), allergens=("milk",), groups=(Z,)),
        item("Lemon Iced Tea", "140.00", "Fresh lemon, black tea and ice", "iced-drink", tags=("VEGAN", "GLUTEN_FREE", "LOW_SUGAR"), groups=(Z,)),
        item("Peach Iced Tea", "160.00", "Black tea, peach syrup and lemon", "iced-drink", tags=("VEGAN", "GLUTEN_FREE"), groups=(Z,)),
        item("Fresh Lemon Soda", "130.00", "Hand-squeezed lemon and soda", "iced-drink", tags=("VEGAN", "GLUTEN_FREE", "DIABETIC_FRIENDLY"), groups=(Z,)),
        item("Cola (300 ml)", "90.00", "Chilled bottle, served with a glass", "iced-drink", tags=("VEGAN", "GLUTEN_FREE")),
        item("Mineral Water (500 ml)", "50.00", "Sealed bottle", "iced-drink", tags=("VEGAN", "GLUTEN_FREE", "DIABETIC_FRIENDLY")),
    )),
    TemplateCategory("Hot Drinks & Desserts", (
        item("Masala Chiya", "70.00", "Milk tea with cardamom, ginger and clove", "masala-tea", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",)),
        item("Milk Coffee", "100.00", "Hot instant coffee with steamed milk", "iced-coffee", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",)),
        item("Hot Chocolate", "180.00", "Cocoa, milk and a marshmallow", "iced-coffee", tags=("VEGETARIAN",), allergens=("milk",)),
        item("Chocolate Lava Cake", "280.00", "Warm cake with a molten centre", "brownie", tags=("VEGETARIAN", "NUT_FREE"), allergens=("gluten", "milk", "egg")),
        item("Chocolate Brownie", "220.00", "Fudgy brownie, walnuts on request", "brownie", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg", "nuts")),
        item("Vanilla Ice Cream (2 scoops)", "150.00", "Two scoops with chocolate sauce", "shake", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",)),
        item("Chocolate Sundae", "220.00", "Ice cream, chocolate sauce and nuts", "shake", tags=("VEGETARIAN",), allergens=("milk", "nuts")),
        item("Gulab Jamun (2 pc)", "120.00", "Warm milk dumplings in cardamom syrup", "juju-dhau", tags=("VEGETARIAN",), allergens=("milk", "gluten")),
        item("Fruit Custard", "180.00", "Chilled custard with seasonal fruit", "juju-dhau", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",)),
        item("Cheesecake Slice", "300.00", "Baked cheesecake with berry compote", "cheesecake", tags=("VEGETARIAN",), allergens=("gluten", "milk", "egg")),
    )),
    TemplateCategory("Breakfast & Snacks", (
        item("Aloo Paratha with Curd", "220.00", "Two stuffed parathas, curd and pickle", "brunch", tags=("VEGETARIAN",), allergens=("gluten", "milk")),
        item("Egg Toast (2 slices)", "150.00", "Toast with scrambled egg and pepper", "brunch", tags=("VEGETARIAN",), allergens=("gluten", "egg", "milk")),
        item("Omelette Toast", "190.00", "Three-egg omelette, onion and chilli", "brunch", tags=("VEGETARIAN", "SPICY"), allergens=("gluten", "egg", "milk"), groups=(P,), spice=True),
        item("Chicken Sausage (4 pc)", "220.00", "Pan-seared sausages with ketchup", "brunch", tags=("NON_VEG",), allergens=("gluten", "milk")),
        item("Samosa (2 pc)", "100.00", "Potato and pea samosa with tamarind chutney", "khaja", tags=("VEGETARIAN", "VEGAN"), allergens=("gluten",)),
        item("Aloo Chop (2 pc)", "90.00", "Spiced potato fritters with achar", "khaja", tags=("VEGETARIAN", "VEGAN"), allergens=("gluten", "mustard")),
        item("Paneer Pakoda", "180.00", "Cheese-stuffed paneer fritters", "khaja", tags=("VEGETARIAN",), allergens=("gluten", "milk")),
        item("Chicken Pakoda", "220.00", "Crisp chicken fritters with mint chutney", "khaja", tags=("NON_VEG",), allergens=("gluten", "egg")),
        item("French Toast", "200.00", "Egg-soaked toast with honey and cinnamon", "brunch", tags=("VEGETARIAN",), allergens=("gluten", "egg", "milk")),
        item("Honey Pancake", "240.00", "Three pancakes with honey and butter", "brunch", tags=("VEGETARIAN",), allergens=("gluten", "egg", "milk")),
    )),
)

assert sum(len(categories.items) for categories in CATEGORIES) == 100
