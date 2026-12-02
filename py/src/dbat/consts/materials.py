"""What things are made of, and what is drunk."""

from __future__ import annotations

from dbat.game_enum import GameEnum

__all__ = ["Liquid", "Material"]


class Material(GameEnum):
    """What an object is made of, the number in its values (Object.material()). A member is `NAME = id, label`."""

    BONE = 0, "bone"
    CERAMIC = 1, "ceramic"
    COPPER = 2, "copper"
    DIAMOND = 3, "diamond"
    GOLD = 4, "gold"
    IRON = 5, "iron"
    LEATHER = 6, "leather"
    MITHRIL = 7, "mithril"
    OBSIDIAN = 8, "obsidian"
    STEEL = 9, "steel"
    STONE = 10, "stone"
    SILVER = 11, "silver"
    WOOD = 12, "wood"
    GLASS = 13, "glass"
    ORGANIC = 14, "organic material"
    CURRENCY = 15, "currency"
    PAPER = 16, "paper"
    COTTON = 17, "cotton"
    SATIN = 18, "satin"
    SILK = 19, "silk"
    BURLAP = 20, "burlap"
    VELVET = 21, "velvet"
    PLATINUM = 22, "platinum"
    ADAMANTINE = 23, "adamantine"
    WOOL = 24, "wool"
    ONYX = 25, "onyx"
    IVORY = 26, "ivory"
    BRASS = 27, "brass"
    MARBLE = 28, "marble"
    BRONZE = 29, "bronze"
    KACHIN = 30, "kachin"
    RUBY = 31, "ruby"
    SAPPHIRE = 32, "sapphire"
    EMERALD = 33, "emerald"
    GEMSTONE = 34, "gemstone"
    GRANITE = 35, "granite"
    ENERGY = 36, "energy"
    HEMP = 37, "hemp"
    CRYSTAL = 38, "crystal"
    EARTH = 39, "earth"
    LIQUID = 40, "liquid"
    CLOTH = 41, "cloth"
    METAL = 42, "metal"
    WAX = 43, "wax"
    OTHER = 44, "other"
    FOOD = 45, "food material"
    OIL = 46, "oil"


class Liquid(GameEnum):
    """What a drink is, the number in its container's values (Object.liquid()). A member is `NAME = id, label, word,
    color, drunk, hunger, thirst`: word is its container's keyword, and the last three what a unit does to who
    drinks it."""

    word: str
    color: str
    drunk: int
    hunger: int
    thirst: int

    def __init__(self, id: int, label: str, word: str, color: str, drunk: int, hunger: int, thirst: int) -> None:
        self.word, self.color = word, color
        self.drunk, self.hunger, self.thirst = drunk, hunger, thirst

    WATER = 0, "water", "water", "clear", 0, 0, 5
    BEER = 1, "beer", "beer", "brown", 3, 1, 1
    WINE = 2, "wine", "wine", "clear", 3, 1, 1
    ALE = 3, "ale", "ale", "brown", 3, 0, 2
    DARK_ALE = 4, "dark ale", "ale", "dark", 4, 0, 2
    WHISKY = 5, "whisky", "whisky", "golden", 6, 0, 0
    LEMONADE = 6, "lemonade", "lemonade", "red", 0, 0, 4
    FIREBREATHER = 7, "firebreather", "firebreather", "green", 6, 0, 0
    LOCAL_SPECIALITY = 8, "local speciality", "local", "brown", 0, 0, 3
    JUICE = 9, "juice", "juice", "light green", 0, 0, 4
    MILK = 10, "milk", "milk", "white", 0, 1, 3
    TEA = 11, "tea", "tea", "brown", 0, 0, 3
    COFFEE = 12, "coffee", "coffee", "black", 0, 0, 3
    BLOOD = 13, "blood", "blood", "red", 0, 0, 2
    SALT_WATER = 14, "salt water", "salt", "clear", 0, 0, 1
    CLEAR_WATER = 15, "clear water", "water", "crystal clear", 0, 0, 8
