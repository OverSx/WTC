"""Offline demonstration product offers; recipes live in the user collection.

Products: name, package size (g / ml / pieces), unit, reference package price.
Prices are fictional GEL values, never live store quotes.
"""

PRODUCTS = {
    "oats": ("Овсяные хлопья", 500, "г", 4.90),
    "milk": ("Молоко", 1000, "мл", 5.50),
    "banana": ("Бананы", 1000, "г", 5.90),
    "egg": ("Яйца", 10, "шт.", 6.80),
    "tomato": ("Помидоры", 1000, "г", 6.90),
    "bread": ("Хлеб цельнозерновой", 400, "г", 3.80),
    "cheese": ("Сыр", 300, "г", 9.50),
    "yogurt": ("Йогурт натуральный", 400, "г", 4.60),
    "apple": ("Яблоки", 1000, "г", 4.20),
    "rice": ("Рис", 1000, "г", 5.90),
    "chicken": ("Куриное филе", 1000, "г", 18.90),
    "pepper": ("Сладкий перец", 1000, "г", 8.90),
    "pasta": ("Паста", 500, "г", 4.50),
    "lentils": ("Красная чечевица", 500, "г", 5.80),
    "carrot": ("Морковь", 1000, "г", 2.90),
    "potato": ("Картофель", 1000, "г", 3.20),
    "fish": ("Филе белой рыбы", 500, "г", 15.90),
    "beans": ("Фасоль консервированная", 400, "г", 4.20),
    "cucumber": ("Огурцы", 1000, "г", 5.50),
    "buckwheat": ("Гречка", 800, "г", 6.40),
}

# User-approved stores; a provider may cover only part of this list.
STORES = ["Carrefour", "Agrohub", "Goodwill", "Magniti", "Nikora", "Spar",
          "Ori Nabiji", "Kalata", "Daily", "Europroduct", "Wolt Market", "Noste"]


# Recipes are stored in the user collection; there are no bundled demo dishes.
RECIPES = []
