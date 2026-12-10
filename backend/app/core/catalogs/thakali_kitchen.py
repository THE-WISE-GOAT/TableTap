"""Thakali Kitchen starter catalog: 100 sets, curries, grills, sides and drinks."""

from __future__ import annotations

from app.core.menu_spec import TemplateCategory, group, item, option
from app.models import SelectionType

P = "Spice Level"
E = "Set Extras"
S = "Sides & Achar"
R = "Portion"
G = "Ghee & Extras"

GROUPS = (
    group(
        P,
        SelectionType.SINGLE,
        (
            option("Mild", default=True),
            option("Medium"),
            option("Hot"),
            option("Extra Hot"),
        ),
        required=True,
    ),
    group(
        E,
        SelectionType.MULTI,
        (
            option("Extra Meat", "180.00"),
            option("Extra Egg", "90.00"),
            option("Extra Dal", "50.00"),
            option("Extra Bhat", "40.00"),
            option("Dahi", "40.00"),
        ),
        max_selections=3,
    ),
    group(
        S,
        SelectionType.MULTI,
        (
            option("Aloo Achar", "80.00"),
            option("Bhatmas Sadeko", "100.00"),
            option("Papad", "30.00"),
        ),
        max_selections=2,
    ),
    group(
        R,
        SelectionType.SINGLE,
        (option("Regular", default=True), option("Large", "120.00")),
    ),
    group(
        G,
        SelectionType.MULTI,
        (
            option("Extra Gundruk", "60.00"),
            option("Extra Achar", "40.00"),
            option("Papad", "30.00"),
            option("Ghee", "40.00"),
        ),
        max_selections=3,
    ),
)

CATEGORIES = (
    TemplateCategory("Thakali Sets", (
        item("Chicken Thakali Set", "520.00", "Bhat, dal, chicken, gundruk, tarkari, achar, papad", "thakali-chicken", tags=("NON_VEG", "NUT_FREE"), allergens=("mustard",), groups=(P, E, S), spice=True, name_ne="चिकन थकाली सेट"),
        item("Mutton Thakali Set", "620.00", "Bhat, dal, slow-cooked mutton, gundruk and achar", "thakali-chicken", tags=("NON_VEG", "NUT_FREE"), allergens=("mustard",), groups=(P, E, S), spice=True, name_ne="मटन थकाली सेट"),
        item("Veg Thakali Set", "420.00", "Bhat, dal, tarkari, gundruk, aloo achar, papad", "thakali-veg", tags=("VEGETARIAN", "NUT_FREE"), allergens=("mustard",), groups=(P, E, S), spice=True, name_ne="भेज थकाली सेट"),
        item("Fish Thakali Set", "560.00", "Bhat, dal, river fish curry, gundruk and achar", "thakali-chicken", tags=("NON_VEG", "NUT_FREE"), allergens=("mustard", "fish"), groups=(P, E, S), spice=True, name_ne="फिस थकाली सेट"),
        item("Buff Thakali Set", "540.00", "Bhat, dal, buff curry, gundruk and tarkari", "thakali-chicken", tags=("NON_VEG",), allergens=("mustard",), groups=(P, E, S), spice=True, name_ne="बफ थकाली सेट"),
        item("Pork Thakali Set", "580.00", "Bhat, dal, pork curry, gundruk and achar", "thakali-chicken", tags=("NON_VEG",), allergens=("mustard",), groups=(P, E, S), spice=True, name_ne="पोर्क थकाली सेट"),
        item("Chicken Sukuti Set", "560.00", "Bhat, dal, dried chicken sukuti and gundruk", "thakali-chicken", tags=("NON_VEG", "NUT_FREE"), allergens=("mustard",), groups=(P, E, S), spice=True),
        item("Egg Thakali Set", "400.00", "Bhat, dal, egg curry, gundruk and achar", "thakali-veg", tags=("VEGETARIAN",), allergens=("egg", "mustard"), groups=(P, E, S), spice=True, name_ne="अण्डा थकाली सेट"),
        item("Gundruk Thakali Set", "430.00", "Bhat, dal, gundruk, aloo tama and achar", "thakali-veg", tags=("VEGETARIAN", "NUT_FREE"), allergens=("mustard",), groups=(P, E, S), spice=True, name_ne="गुन्द्रुक थकाली सेट"),
        item("Dahi Thakali Set", "450.00", "Veg set with a bowl of fresh dahi", "thakali-veg", tags=("VEGETARIAN",), allergens=("milk", "mustard"), groups=(P, E, S), spice=True),
        item("Mutton Sukuti Set", "640.00", "Bhat, dal, mutton sukuti, gundruk and achar", "thakali-chicken", tags=("NON_VEG",), allergens=("mustard",), groups=(P, E, S), spice=True),
        item("Special Thakali Platter", "780.00", "Chicken, mutton, sukuti, gundruk, achar and dahi", "thakali-chicken", tags=("NON_VEG", "SPICY"), allergens=("milk", "mustard"), groups=(P, E, S), spice=True),
    )),
    TemplateCategory("Dal Bhat & Tarkari", (
        item("Dal Bhat Tarkari", "350.00", "Rice, lentil dal, seasonal tarkari and achar", "dal-bhat", tags=("VEGETARIAN", "NUT_FREE"), allergens=("mustard",), groups=(P, E, S), spice=True, name_ne="दाल भात तरकारी"),
        item("Dal Bhat with Chicken", "480.00", "Dal bhat with a bowl of chicken curry", "dal-bhat", tags=("NON_VEG",), allergens=("mustard",), groups=(P, E, S), spice=True),
        item("Dal Bhat with Mutton", "560.00", "Dal bhat and slow-cooked mutton", "dal-bhat", tags=("NON_VEG",), allergens=("mustard",), groups=(P, E, S), spice=True),
        item("Dal Bhat with Fish", "520.00", "Dal bhat with river fish curry", "dal-bhat", tags=("NON_VEG",), allergens=("fish", "mustard"), groups=(P, E, S), spice=True),
        item("Dal Bhat with Egg", "400.00", "Dal bhat with two-egg curry", "dal-bhat", tags=("VEGETARIAN",), allergens=("egg", "mustard"), groups=(P, E, S), spice=True),
        item("Khasi Dal Bhat", "580.00", "Goat curry, dal, bhat and gundruk", "dal-bhat", tags=("NON_VEG",), allergens=("mustard",), groups=(P, E, S), spice=True),
        item("Veg Dal Bhat", "300.00", "Rice, dal, two vegetables and achar", "dal-bhat", tags=("VEGETARIAN", "VEGAN", "NUT_FREE"), allergens=("mustard",), groups=(P, E, S), spice=True),
        item("Buff Dal Bhat", "500.00", "Dal bhat with buff curry", "dal-bhat", tags=("NON_VEG",), allergens=("mustard",), groups=(P, E, S), spice=True),
    )),
    TemplateCategory("Gundruk & Aloo Tama", (
        item("Gundruk Sadeko", "150.00", "Fermented greens, onion, chilli, mustard oil", "gundruk", tags=("VEGAN", "GLUTEN_FREE", "NUT_FREE", "SPICY"), allergens=("mustard",), groups=(P,), spice=True, name_ne="गुन्द्रुक सदेको"),
        item("Gundruk ko Jhol", "120.00", "Tangy gundruk soup with tomato and timur", "gundruk", tags=("VEGAN", "GLUTEN_FREE", "LOW_SUGAR"), allergens=("mustard",), groups=(P,), spice=True),
        item("Aloo Tama Bodi", "260.00", "Bamboo shoot, potato and black-eyed beans", "aloo-tama", tags=("VEGAN", "GLUTEN_FREE", "NUT_FREE"), allergens=("mustard",), groups=(P, S), spice=True, name_ne="आलु टामा बोडी"),
        item("Aloo Tama with Bamboo", "280.00", "Extra bamboo shoot, slow cooked", "aloo-tama", tags=("VEGAN", "GLUTEN_FREE"), allergens=("mustard",), groups=(P, S), spice=True),
        item("Gundruk with Dahi", "180.00", "Gundruk sadeko with a spoon of dahi", "gundruk", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk", "mustard"), groups=(P,), spice=True),
        item("Aloo Sadeko", "140.00", "Boiled potato, timur, chilli and lemon", "aloo-tama", tags=("VEGAN", "GLUTEN_FREE", "SPICY"), allergens=("mustard",), groups=(P,), spice=True),
        item("Tama ko Jhol", "160.00", "Bamboo shoot soup with potato", "aloo-tama", tags=("VEGAN", "GLUTEN_FREE", "LOW_SUGAR"), allergens=("mustard",), groups=(P,), spice=True),
        item("Gundruk Pakoda", "180.00", "Gundruk fritters with tomato achar", "gundruk", tags=("VEGETARIAN",), allergens=("gluten", "mustard"), groups=(P,), spice=True),
        item("Aloo Tama with Buff", "320.00", "Aloo tama with dried buff pieces", "aloo-tama", tags=("NON_VEG", "SPICY"), allergens=("mustard",), groups=(P, S), spice=True),
        item("Gundruk Ra Aloo", "200.00", "Gundruk stir-fried with potato", "gundruk", tags=("VEGAN", "GLUTEN_FREE"), allergens=("mustard",), groups=(P,), spice=True),
    )),
    TemplateCategory("Sekuwa & Grills", (
        item("Chicken Sekuwa", "380.00", "Charcoal-grilled chicken, timur salt, chiura", "sekuwa-chicken", tags=("NON_VEG", "GLUTEN_FREE", "SPICY"), allergens=("mustard",), groups=(P, S), spice=True, name_ne="चिकन सेकुवा"),
        item("Pork Sekuwa", "420.00", "Charcoal-grilled pork with fresh salad", "sekuwa-pork", tags=("NON_VEG", "GLUTEN_FREE", "SPICY"), allergens=("mustard",), groups=(P, S), spice=True, name_ne="पोर्क सेकुवा"),
        item("Buff Sekuwa", "400.00", "Buff strips grilled with timur and chilli", "sekuwa-chicken", tags=("NON_VEG", "GLUTEN_FREE", "SPICY"), allergens=("mustard",), groups=(P, S), spice=True),
        item("Mutton Sekuwa", "480.00", "Mutton pieces, charcoal grilled", "sekuwa-chicken", tags=("NON_VEG", "GLUTEN_FREE"), allergens=("mustard",), groups=(P, S), spice=True),
        item("Chicken Choila", "320.00", "Charred chicken with timur and mustard oil", "sekuwa-chicken", tags=("NON_VEG", "GLUTEN_FREE", "SPICY"), allergens=("mustard",), groups=(P,), spice=True, name_ne="कुखुराको छोयला"),
        item("Buff Choila", "340.00", "Smoked buff tossed with garlic and chilli", "sekuwa-chicken", tags=("NON_VEG", "GLUTEN_FREE", "SPICY"), allergens=("mustard",), groups=(P,), spice=True),
        item("Chicken Tikka", "360.00", "Yogurt-marinated chicken from the tandoor", "sekuwa-chicken", tags=("NON_VEG", "GLUTEN_FREE"), allergens=("milk", "mustard"), groups=(P, S), spice=True),
        item("Pork Ribs", "520.00", "Slow-grilled ribs with timur glaze", "sekuwa-pork", tags=("NON_VEG", "GLUTEN_FREE"), allergens=("mustard",), groups=(P, S), spice=True),
        item("Grilled Chicken Half", "550.00", "Half chicken, grilled with local spices", "sekuwa-chicken", tags=("NON_VEG", "GLUTEN_FREE"), allergens=("mustard",), groups=(P, S), spice=True),
        item("Chicken Lollipop", "350.00", "Frenched wings with chilli garlic glaze", "sekuwa-chicken", tags=("NON_VEG", "SPICY"), allergens=("gluten", "soy"), groups=(P,), spice=True),
        item("Mutton Chops", "620.00", "Four chops, grilled with timur", "sekuwa-chicken", tags=("NON_VEG", "GLUTEN_FREE"), allergens=("mustard",), groups=(P, S), spice=True),
        item("Mixed Grill Platter", "850.00", "Chicken, mutton, pork and sukuti with achar", "sekuwa-chicken", tags=("NON_VEG", "SPICY"), allergens=("mustard",), groups=(P, S), spice=True),
    )),
    TemplateCategory("Sukuti & Dried Meats", (
        item("Buff Sukuti Sadeko", "320.00", "Dried buff with onion, chilli, timur, mustard oil", "sukuti", tags=("NON_VEG", "GLUTEN_FREE", "SPICY"), allergens=("mustard",), groups=(P,), spice=True, name_ne="बफ सुकुटी सदेको"),
        item("Chicken Sukuti", "340.00", "Dried chicken, fried with chilli and garlic", "sukuti", tags=("NON_VEG", "GLUTEN_FREE", "SPICY"), allergens=("mustard",), groups=(P,), spice=True),
        item("Sukuti Curry", "380.00", "Sukuti simmered in a tomato gravy", "sukuti", tags=("NON_VEG", "SPICY"), allergens=("mustard",), groups=(P, S), spice=True),
        item("Sukuti with Chiura", "280.00", "Dried meat with beaten rice and achar", "chiura", tags=("NON_VEG", "GLUTEN_FREE"), allergens=("mustard",), groups=(P, S), spice=True),
        item("Dried Fish Sadeko", "300.00", "Dried river fish with onion and timur", "sukuti", tags=("NON_VEG", "GLUTEN_FREE", "SPICY"), allergens=("fish", "mustard"), groups=(P,), spice=True),
        item("Buff Sukuti Fry", "350.00", "Crisp-fried sukuti with timur salt", "sukuti", tags=("NON_VEG", "GLUTEN_FREE"), allergens=("mustard",), groups=(P,), spice=True),
        item("Sukuti ko Jhol", "300.00", "Sukuti soup with tomato and timur", "sukuti", tags=("NON_VEG", "GLUTEN_FREE"), allergens=("mustard",), groups=(P,), spice=True),
        item("Sukuti Platter", "480.00", "Buff and chicken sukuti with chiura and achar", "sukuti", tags=("NON_VEG", "SPICY"), allergens=("mustard",), groups=(P, S), spice=True),
    )),
    TemplateCategory("Chiura, Dhido & Grains", (
        item("Chiura with Sukuti", "280.00", "Beaten rice, sukuti sadeko and aloo achar", "chiura", tags=("NON_VEG", "GLUTEN_FREE"), allergens=("mustard",), groups=(P, S), spice=True),
        item("Chiura with Aloo Achar", "180.00", "Beaten rice with tangy potato pickle", "chiura", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("mustard",), groups=(P,), spice=True, name_ne="चिउरा र आलु अचार"),
        item("Buckwheat Dhido with Ghee", "300.00", "Warm buckwheat dhido, ghee and honey", "dhido", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), groups=(G,), name_ne="फापरको ढिडो"),
        item("Dhido Set with Gundruk", "350.00", "Buckwheat dhido, gundruk jhol, dahi, papad", "dhido", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk", "mustard"), groups=(P, S), spice=True),
        item("Millet Dhido", "280.00", "Kodo dhido with gundruk soup", "dhido", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("mustard",), groups=(P, G), spice=True),
        item("Maize Dhido", "260.00", "Corn-flour dhido with seasonal saag", "dhido", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("mustard",), groups=(P, G), spice=True),
        item("Dhido with Chicken Curry", "480.00", "Buckwheat dhido and village chicken curry", "dhido", tags=("NON_VEG", "GLUTEN_FREE", "SPICY"), allergens=("mustard",), groups=(P, S), spice=True),
        item("Chiura with Choila", "320.00", "Beaten rice with smoked chicken choila", "chiura", tags=("NON_VEG", "GLUTEN_FREE"), allergens=("mustard",), groups=(P, S), spice=True),
        item("Sattu", "150.00", "Roasted gram flour with water and salt", "chiura", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("mustard",), groups=(G,)),
        item("Vegetable Fried Rice", "260.00", "Wok-fried rice with seasonal vegetables", "dal-bhat", tags=("VEGETARIAN", "VEGAN"), allergens=("soy",), groups=(P, R), spice=True),
    )),
    TemplateCategory("Achar & Sides", (
        item("Aloo Achar", "120.00", "Boiled potato, sesame, lemon and chilli", "achar", tags=("VEGAN", "GLUTEN_FREE", "SPICY"), allergens=("mustard", "sesame"), groups=(P,), spice=True, name_ne="आलु अचार"),
        item("Bhatmas Sadeko", "150.00", "Fried soybeans with onion and timur", "achar", tags=("VEGAN", "GLUTEN_FREE", "SPICY"), allergens=("soy", "mustard"), groups=(P,), spice=True),
        item("Tomato Achar", "100.00", "Charred tomato, sesame and chilli", "achar", tags=("VEGAN", "GLUTEN_FREE"), allergens=("sesame", "mustard"), groups=(P,), spice=True),
        item("Cucumber Achar", "90.00", "Cool cucumber with lemon and timur", "achar", tags=("VEGAN", "GLUTEN_FREE", "LOW_SUGAR"), allergens=("mustard",)),
        item("Mula Achar", "100.00", "Radish pickle with mustard seeds", "achar", tags=("VEGAN", "GLUTEN_FREE"), allergens=("mustard",)),
        item("Dahi", "80.00", "Fresh set yogurt in a clay bowl", "juju-dhau", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",)),
        item("Papad", "30.00", "Crisp lentil wafer", "khaja", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("mustard",)),
        item("Saag", "120.00", "Seasonal greens stir-fried with garlic", "gundruk", tags=("VEGAN", "GLUTEN_FREE"), allergens=("mustard",)),
        item("Rai ko Saag", "140.00", "Mustard greens with a little ghee", "gundruk", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk", "mustard")),
        item("Chana Sadeko", "160.00", "Chickpeas with onion, lemon and chilli", "achar", tags=("VEGAN", "GLUTEN_FREE", "SPICY"), allergens=("mustard",), groups=(P,), spice=True),
        item("Wai Wai Sadeko", "120.00", "Crushed noodles with onion and timur", "khaja", tags=("VEGETARIAN", "SPICY"), allergens=("gluten", "mustard"), groups=(P,), spice=True),
        item("Paneer Sadeko", "220.00", "Fresh paneer with lemon and chilli", "achar", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk", "mustard")),
    )),
    TemplateCategory("Snacks & Khaja", (
        item("Samosa (2 pc)", "100.00", "Potato and pea samosa with tamarind chutney", "khaja", tags=("VEGETARIAN", "VEGAN"), allergens=("gluten",)),
        item("Aloo Chop (2 pc)", "90.00", "Spiced potato fritters with achar", "khaja", tags=("VEGETARIAN", "VEGAN"), allergens=("gluten", "mustard")),
        item("Bara", "180.00", "Black lentil griddle cake, egg on request", "khaja", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("mustard", "egg"), groups=(E,)),
        item("Chatamari", "200.00", "Rice-flour crepe with egg and minced buff", "khaja", tags=("NON_VEG", "GLUTEN_FREE"), allergens=("egg", "mustard"), groups=(P,), spice=True),
        item("Sel Roti", "100.00", "Crisp rice-flour ring with aloo achar", "sel-roti", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("mustard",), name_ne="सेल रोटी"),
        item("Puri Tarkari", "180.00", "Two puris with potato curry", "khaja", tags=("VEGETARIAN",), allergens=("gluten", "mustard")),
        item("Paneer Pakoda", "180.00", "Cheese-stuffed paneer fritters", "khaja", tags=("VEGETARIAN",), allergens=("gluten", "milk")),
        item("Chicken Pakoda", "220.00", "Crisp chicken fritters with mint chutney", "khaja", tags=("NON_VEG",), allergens=("gluten", "egg")),
        item("Yomari", "150.00", "Steamed rice dumpling with chaku", "juju-dhau", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("sesame",)),
        item("Lakhamari", "80.00", "Crisp Newari festival bread", "sel-roti", tags=("VEGETARIAN",), allergens=("gluten",)),
    )),
    TemplateCategory("Desserts", (
        item("Juju Dhau", "150.00", "Bhaktapur king curd in a clay pot", "juju-dhau", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), name_ne="जुजु धौ"),
        item("Sikarni", "180.00", "Hung curd with cardamom and nuts", "juju-dhau", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk", "nuts")),
        item("Gulab Jamun (2 pc)", "120.00", "Warm milk dumplings in cardamom syrup", "juju-dhau", tags=("VEGETARIAN",), allergens=("milk", "gluten")),
        item("Kheer", "160.00", "Rice pudding with cardamom and raisins", "juju-dhau", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk", "nuts")),
        item("Fruit Custard", "180.00", "Chilled custard with seasonal fruit", "juju-dhau", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",)),
        item("Chaku Yomari", "180.00", "Rice dumpling filled with jaggery and sesame", "juju-dhau", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("sesame",)),
        item("Lal Mohan", "130.00", "Fried dough ball in warm syrup", "juju-dhau", tags=("VEGETARIAN",), allergens=("milk", "gluten")),
        item("Vanilla Ice Cream", "150.00", "Two scoops with chocolate sauce", "juju-dhau", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",)),
    )),
    TemplateCategory("Drinks", (
        item("Masala Chiya", "80.00", "Milk tea with cardamom, ginger and clove", "thakali-chiya", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",), name_ne="मसला चिया"),
        item("Milk Chiya", "60.00", "Strong milk tea, brewed to order", "thakali-chiya", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",)),
        item("Black Tea", "40.00", "Loose-leaf black tea, no milk", "thakali-chiya", tags=("VEGAN", "GLUTEN_FREE", "LOW_SUGAR")),
        item("Mohi", "60.00", "Chilled buttermilk with cumin and salt", "mohi", tags=("VEGETARIAN", "GLUTEN_FREE", "LOW_SUGAR"), allergens=("milk",), name_ne="मोही"),
        item("Lassi", "120.00", "Sweet or salted yogurt drink", "mohi", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",)),
        item("Mango Lassi", "150.00", "Mango, yogurt and a little sugar", "mohi", tags=("VEGETARIAN", "GLUTEN_FREE"), allergens=("milk",)),
        item("Fresh Lemon Soda", "120.00", "Lemon, soda and optional sugar", "mohi", tags=("VEGAN", "GLUTEN_FREE", "DIABETIC_FRIENDLY")),
        item("Local Aila (60 ml)", "200.00", "Home-distilled millet spirit", "thakali-chiya", tags=("VEGAN", "GLUTEN_FREE"), allergens=("millet",)),
        item("Tongba", "250.00", "Warm millet beer served in a bamboo pot", "thakali-chiya", tags=("VEGAN", "GLUTEN_FREE"), allergens=("millet",)),
        item("Hot Lemon with Honey", "100.00", "Lemon, honey and hot water", "thakali-chiya", tags=("VEGETARIAN", "GLUTEN_FREE")),
    )),
)

assert sum(len(categories.items) for categories in CATEGORIES) == 100
