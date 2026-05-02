"""
CK3 DNA Generator - Flet + Ollama/OpenRouter
Cross-platform, thread-safe, key-secured, and actually parse-resistant.
"""
import flet as ft
import threading
import base64
import json
import re
import os
import urllib.request
import urllib.error
import requests
from pathlib import Path
from dotenv import load_dotenv
import random

try:
    import pyperclip
    CLIPBOARD_AVAILABLE = True
except ImportError:
    CLIPBOARD_AVAILABLE = False

load_dotenv()
OPENROUTER_KEY = os.getenv("OPENROUTER_API_KEY", "")

BG      = "#0e0b08"
PANEL   = "#181410"
CARD    = "#251c0f"
ACCENT  = "#c8922a"
ACCENT2 = "#8b1a1a"
TXT     = "#e8d5a3"
MUTED   = "#7a6548"
SUCCESS = "#7ab648"
WARN    = "#d4801a"
BORDER  = "#5a3e20"
GOLD_DIM= "#6b4f1a"

class State:
    image_path = ""
    gender = "female"
    dna_result = ""
    ollama_model = "llava"
    api_provider = "ollama"

state = State()

def build_prompt(gender):
    return f"""You are a forensic portrait analyst for a game. Examine the person's face in the photo very carefully. Gender assumption: {gender}.
Output ONLY valid JSON (no markdown, no explanation). Use the exact keys and allowed values below.
{{
  "face_shape": "oval|round|square|heart|diamond",
  "skin_tone": "very_light|light|medium|olive|brown|dark",
  "eye_color": "blue|blue_green|green|hazel|brown|dark_brown|gray",
  "hair_color": "blonde|light_brown|brown|dark_brown|black|red|auburn|gray|white",
  "hair_texture": "straight|wavy|curly",
  "hair_volume": "low|medium|high",
  "forehead_height": "low|medium|high",
  "forehead_width": "narrow|medium|wide",
  "forehead_angle": "sloped|average|vertical",
  "forehead_roundness": "flat|average|round",
  "brow_ridge_height": "low|medium|high",
  "eyebrow_shape": "straight|arched|rounded|s_curved",
  "eyebrow_thickness": "thin|medium|thick",
  "eyebrow_inner_height": "low|medium|high",
  "eyebrow_outer_height": "low|medium|high",
  "eyebrow_distance": "close|medium|wide",
  "eye_size": "small|medium|large",
  "eye_distance": "close|medium|wide",
  "eye_depth": "deep_set|average|protruding",
  "eye_angle": "downward|neutral|upward",
  "eye_fold": "monolid|hooded|double_eyelid",
  "eye_shape": "almond|round|narrow|wide_set",
  "upper_lid_exposure": "low|medium|high",
  "lower_lid_fullness": "low|medium|high",
  "cheekbone_prominence": "low|medium|high",
  "cheekbone_width": "narrow|medium|wide",
  "cheekbone_forward": "recessed|average|forward",
  "cheek_fat": "lean|average|full",
  "nose_size": "small|medium|large",
  "nose_length": "short|medium|long",
  "nose_bridge_width": "narrow|medium|wide",
  "nose_tip_width": "narrow|medium|wide",
  "nose_tip_angle": "upturned|neutral|downturned",
  "nose_profile": "concave|straight|convex",
  "nostril_width": "narrow|medium|wide",
  "philtrum_depth": "shallow|medium|deep",
  "philtrum_width": "narrow|medium|wide",
  "lip_fullness": "thin|medium|full",
  "upper_lip_size": "thin|medium|full",
  "lower_lip_size": "thin|medium|full",
  "lip_width": "narrow|medium|wide",
  "lip_definition": "weak|medium|sharp",
  "chin_forward": "recessed|average|protruding",
  "chin_height": "short|medium|tall",
  "chin_width": "narrow|medium|wide",
  "jaw_width": "narrow|medium|wide",
  "jaw_angle": "flat|medium|steep",
  "jaw_definition": "weak|medium|strong",
  "ear_size": "small|medium|large",
  "ear_protrusion": "flat|medium|protruding",
  "ear_lobe": "attached|free",
  "age_estimate": "young|young_adult|adult|middle|older",
  "expression_brow_wrinkles": 0-255,
  "expression_eye_wrinkles": 0-255,
  "expression_forehead_wrinkles": 0-255
}}
Pay special attention to the skin tone: observe the true complexion of the face, ignoring any harsh lighting or shadow. Do NOT copy placeholder text."""

try:
    from json_repair import repair_json
    def parse_json_safe(raw: str) -> dict:
        clean = re.sub(r"```json|```", "", raw).strip()
        return repair_json(clean, return_objects=True) if clean else {}
except ImportError:
    def parse_json_safe(raw: str) -> dict:
        clean = re.sub(r"```json|```", "", raw).strip()
        match = re.search(r'\{[\s\S]*\}', clean)
        return json.loads(match.group()) if match else {}

def trait_val(value, low=30, mid=128, high=225):
    if value in ("small", "short", "thin", "narrow", "low", "recessed", "flat",
                 "lean", "weak", "concave", "downturned", "close", "monolid", "shallow"):
        return low
    elif value in ("large", "long", "thick", "wide", "high", "protruding", "full",
                   "strong", "convex", "upturned", "far", "double_eyelid", "deep"):
        return high
    else:
        return mid

def build_dna_from_analysis(analysis: dict, gender: str) -> str:
    HAIR = {
        "blonde": "210 210 210 210", "light_brown": "190 190 190 190",
        "brown": "180 207 180 207", "dark_brown": "150 170 150 170",
        "black": "120 140 120 140", "red": "30 30 30 30", "auburn": "35 20 25 25",
        "gray": "200 200 200 200", "white": "240 240 240 240"
    }
    SKIN = {
        "very_light": "220 170 220 170", "light": "200 155 200 155",
        "medium": "141 103 141 103", "olive": "160 110 160 110",
        "brown": "100 65 100 65", "dark": "80 45 80 45"
    }
    EYE = {
        "blue": "200 200 200 200", "blue_green": "170 190 170 190",
        "green": "100 100 100 100", "hazel": "90 90 90 90",
        "brown": "28 132 28 132", "dark_brown": "15 80 15 80",
        "gray": "180 180 180 180"
    }

    hair = HAIR.get(analysis.get("hair_color", "brown"), "180 207 180 207")
    skin = SKIN.get(analysis.get("skin_tone", "medium"), "141 103 141 103")
    eye  = EYE.get(analysis.get("eye_color", "brown"), "28 132 28 132")

    has_detailed = any(k in analysis for k in ("eye_size", "nose_size", "forehead_height"))
    if not has_detailed:
        jaw = analysis.get("jaw_type", "medium")
        lips = analysis.get("lips", "medium")
        nose = analysis.get("nose_type", "medium")
        cheek = analysis.get("cheekbones", "medium")
        eye_s = analysis.get("eye_shape", "almond")
        jaw_angle_val   = 149 if jaw in ("strong", "square") else 108 if jaw == "soft" else 128
        jaw_width_val   = 117 if jaw == "soft" else 134 if jaw == "square" else 128
        upper_lip_val   = 200 if lips == "full" else 80 if lips == "thin" else 128
        lower_lip_val   = 80  if lips == "thin" else 150 if lips == "full" else 94
        nose_forward_val= 108 if nose == "upturned" else 140 if nose == "wide" else 120
        cheek_height_val= 38  if cheek in ("high", "prominent") else 100 if cheek == "low" else 70
        eye_size_val    = 71  if eye_s == "hooded" else 100 if eye_s == "round" else 85
        eye_fold_val    = 164 if eye_s == "almond" else 100
        forehead_height = 128
        forehead_width = 128
        forehead_angle = 128
        forehead_round = 128
        brow_ridge = 128
        eyebrow_shape_val = 128
        eyebrow_thickness = 128
        eye_distance = 128
        eye_depth = 128
        eye_angle_val = 128
        upper_lid_exposure = 128
        lower_lid_fullness = 128
        cheekbone_prominence = cheek_height_val
        cheekbone_width = 128
        cheekbone_forward = 128
        cheek_fat_val = 128
        nose_size = 128
        nose_length = 128
        nose_bridge_width = 128
        nose_tip_width_val = 128
        nose_tip_angle = 128
        nostril_width_val = 128
        philtrum_depth_val = 128
        philtrum_width_val = 128
        lip_def = 128
        chin_forward = 128
        chin_height = 128
        chin_width = 128
        jaw_width_dna = jaw_width_val
        jaw_def_val = 128
        ear_size_val = 128
        ear_protrusion_val = 128
        ear_lobe_val = 128
        age_str = analysis.get("age_estimate", "adult")
        AGE_MAP = {"young": 0, "young_adult": 40, "adult": 120, "middle": 200, "older": 255}
        age_val = AGE_MAP.get(age_str, 120)
        hair_type_val = 128
        hair_volume_val = 128
        brow_wrinkles = 0
        eye_wrinkles = 0
        forehead_wrinkles = 0
    else:
        jaw_angle_val = trait_val(analysis.get("jaw_angle", "medium"), 60, 128, 200)
        jaw_width_dna = trait_val(analysis.get("jaw_width", "medium"), 60, 128, 200)
        chin_forward = trait_val(analysis.get("chin_forward", "average"), 40, 128, 210)
        chin_height = trait_val(analysis.get("chin_height", "medium"), 40, 128, 210)
        chin_width  = trait_val(analysis.get("chin_width", "medium"), 60, 128, 200)
        nose_size = trait_val(analysis.get("nose_size", "medium"), 30, 128, 225)
        nose_length = trait_val(analysis.get("nose_length", "medium"), 30, 128, 225)
        nose_forward_val = trait_val(analysis.get("nose_profile", "straight"), 80, 128, 180)
        nose_tip_angle = trait_val(analysis.get("nose_tip_angle", "neutral"), 30, 128, 225)
        cheekbone_prominence = trait_val(analysis.get("cheekbone_prominence", "medium"), 40, 128, 220)
        cheekbone_width   = trait_val(analysis.get("cheekbone_width", "medium"), 60, 128, 200)
        cheekbone_forward = trait_val(analysis.get("cheekbone_forward", "average"), 60, 128, 200)
        eye_size_val      = trait_val(analysis.get("eye_size", "medium"), 40, 128, 220)
        eye_distance      = trait_val(analysis.get("eye_distance", "medium"), 40, 128, 220)
        eye_depth         = trait_val(analysis.get("eye_depth", "average"), 40, 128, 220)
        eye_angle_val     = trait_val(analysis.get("eye_angle", "neutral"), 30, 128, 225)
        eye_fold_val      = trait_val(analysis.get("eye_fold", "double_eyelid"), 20, 128, 240)
        upper_lid_exposure = trait_val(analysis.get("upper_lid_exposure", "medium"), 30, 128, 225)
        lower_lid_fullness = trait_val(analysis.get("lower_lid_fullness", "medium"), 30, 128, 225)
        lip_width = trait_val(analysis.get("lip_width", "medium"), 60, 128, 200)
        upper_lip_val = trait_val(analysis.get("upper_lip_size", "medium"), 30, 128, 225)
        lower_lip_val = trait_val(analysis.get("lower_lip_size", "medium"), 30, 128, 225)
        lip_def       = trait_val(analysis.get("lip_definition", "medium"), 30, 128, 225)
        forehead_height = trait_val(analysis.get("forehead_height", "medium"), 40, 128, 220)
        forehead_width  = trait_val(analysis.get("forehead_width", "medium"), 60, 128, 200)
        forehead_angle  = trait_val(analysis.get("forehead_angle", "average"), 40, 128, 220)
        forehead_round  = trait_val(analysis.get("forehead_roundness", "average"), 40, 128, 220)
        brow_ridge      = trait_val(analysis.get("brow_ridge_height", "medium"), 40, 128, 220)
        eyebrow_shape_val = {"straight": 0, "arched": 128, "rounded": 180, "s_curved": 220}.get(
            analysis.get("eyebrow_shape", "arched"), 128)
        eyebrow_thickness = trait_val(analysis.get("eyebrow_thickness", "medium"), 40, 128, 220)
        ear_size_val = trait_val(analysis.get("ear_size", "medium"), 40, 128, 220)
        ear_protrusion_val = trait_val(analysis.get("ear_protrusion", "medium"), 40, 128, 220)
        ear_lobe_val = 0 if analysis.get("ear_lobe") == "attached" else 128
        age_str = analysis.get("age_estimate", "adult")
        AGE_MAP = {"young": 0, "young_adult": 40, "adult": 120, "middle": 200, "older": 255}
        age_val = AGE_MAP.get(age_str, 120)
        hair_type_val = {"straight": 0, "wavy": 128, "curly": 255}.get(
            analysis.get("hair_texture", "wavy"), 128)
        hair_volume_val = trait_val(analysis.get("hair_volume", "medium"), 40, 128, 220)
        cheek_fat_val = trait_val(analysis.get("cheek_fat", "average"), 40, 128, 220)
        nose_bridge_width = trait_val(analysis.get("nose_bridge_width", "medium"), 60, 128, 200)
        nose_tip_width_val = trait_val(analysis.get("nose_tip_width", "medium"), 60, 128, 200)
        nostril_width_val = trait_val(analysis.get("nostril_width", "medium"), 60, 128, 200)
        philtrum_depth_val = trait_val(analysis.get("philtrum_depth", "medium"), 40, 128, 220)
        philtrum_width_val = trait_val(analysis.get("philtrum_width", "medium"), 40, 128, 220)
        jaw_def_val = trait_val(analysis.get("jaw_definition", "medium"), 30, 128, 220)
        brow_wrinkles = int(analysis.get("expression_brow_wrinkles", 0))
        eye_wrinkles = int(analysis.get("expression_eye_wrinkles", 0))
        forehead_wrinkles = int(analysis.get("expression_forehead_wrinkles", 0))

    seed = random.randint(1000000000, 9999999999)
    g = 128

    dna = (
        f'ruler_designer_{seed}={{\n'
        f'\ttype={gender}\n'
        f'\tid=0\n'
        f'\trandom_seed=0\n'
        f'\tgenes={{\n'
        f'\t\thair_color={{ {hair} }}\n'
        f'\t\tskin_color={{ {skin} }}\n'
        f'\t\teye_color={{ {eye} }}\n'
        f'\t\tgene_chin_forward={{ "chin_forward_pos" {chin_forward} "chin_forward_pos" {chin_forward} }}\n'
        f'\t\tgene_chin_height={{ "chin_height_neg" {chin_height} "chin_height_neg" {chin_height} }}\n'
        f'\t\tgene_chin_width={{ "chin_width_neg" {chin_width} "chin_width_neg" {chin_width} }}\n'
        f'\t\tgene_eye_angle={{ "eye_angle_neg" {eye_angle_val} "eye_angle_neg" {eye_angle_val} }}\n'
        f'\t\tgene_eye_depth={{ "eye_depth_neg" {eye_depth} "eye_depth_neg" {eye_depth} }}\n'
        f'\t\tgene_eye_height={{ "eye_height_pos" {upper_lid_exposure} "eye_height_pos" {upper_lid_exposure} }}\n'
        f'\t\tgene_eye_distance={{ "eye_distance_pos" {eye_distance} "eye_distance_pos" {eye_distance} }}\n'
        f'\t\tgene_eye_shut={{ "eye_shut_neg" {g} "eye_shut_neg" {g} }}\n'
        f'\t\tgene_forehead_angle={{ "forehead_angle_pos" {forehead_angle} "forehead_angle_pos" {forehead_angle} }}\n'
        f'\t\tgene_forehead_brow_height={{ "forehead_brow_height_pos" {brow_ridge} "forehead_brow_height_pos" {brow_ridge} }}\n'
        f'\t\tgene_forehead_roundness={{ "forehead_roundness_neg" {forehead_round} "forehead_roundness_neg" {forehead_round} }}\n'
        f'\t\tgene_forehead_width={{ "forehead_width_neg" {forehead_width} "forehead_width_neg" {forehead_width} }}\n'
        f'\t\tgene_forehead_height={{ "forehead_height_neg" {forehead_height} "forehead_height_neg" {forehead_height} }}\n'
        f'\t\tgene_head_height={{ "head_height_neg" {g} "head_height_neg" {g} }}\n'
        f'\t\tgene_head_width={{ "head_width_pos" {g} "head_width_pos" {g} }}\n'
        f'\t\tgene_head_profile={{ "head_profile_pos" {g} "head_profile_pos" {g} }}\n'
        f'\t\tgene_head_top_height={{ "head_top_height_pos" {g} "head_top_height_pos" {g} }}\n'
        f'\t\tgene_head_top_width={{ "head_top_width_pos" {g} "head_top_width_pos" {g} }}\n'
        f'\t\tgene_jaw_angle={{ "jaw_angle_pos" {jaw_angle_val} "jaw_angle_pos" {jaw_angle_val} }}\n'
        f'\t\tgene_jaw_forward={{ "jaw_forward_pos" {g} "jaw_forward_pos" {g} }}\n'
        f'\t\tgene_jaw_height={{ "jaw_height_neg" {g} "jaw_height_neg" {g} }}\n'
        f'\t\tgene_jaw_width={{ "jaw_width_neg" {jaw_width_dna} "jaw_width_neg" {jaw_width_dna} }}\n'
        f'\t\tgene_mouth_corner_depth={{ "mouth_corner_depth_pos" {g} "mouth_corner_depth_pos" {g} }}\n'
        f'\t\tgene_mouth_corner_height={{ "mouth_corner_height_pos" {g} "mouth_corner_height_pos" {g} }}\n'
        f'\t\tgene_mouth_forward={{ "mouth_forward_neg" {g} "mouth_forward_neg" {g} }}\n'
        f'\t\tgene_mouth_height={{ "mouth_height_pos" {g} "mouth_height_pos" {g} }}\n'
        f'\t\tgene_mouth_width={{ "mouth_width_neg" {lip_width} "mouth_width_neg" {lip_width} }}\n'
        f'\t\tgene_mouth_upper_lip_size={{ "mouth_upper_lip_size_pos" {upper_lip_val} "mouth_upper_lip_size_pos" {upper_lip_val} }}\n'
        f'\t\tgene_mouth_lower_lip_size={{ "mouth_lower_lip_size_neg" {lower_lip_val} "mouth_lower_lip_size_neg" {lower_lip_val} }}\n'
        f'\t\tgene_mouth_open={{ "mouth_open_neg" 3 "mouth_open_neg" 3 }}\n'
        f'\t\tgene_neck_length={{ "neck_length_neg" {g} "neck_length_neg" {g} }}\n'
        f'\t\tgene_neck_width={{ "neck_width_neg" {g} "neck_width_neg" {g} }}\n'
        f'\t\tgene_bs_cheek_forward={{ "cheek_forward_pos" {cheekbone_forward} "cheek_forward_pos" {cheekbone_forward} }}\n'
        f'\t\tgene_bs_cheek_height={{ "cheek_height_neg" {cheekbone_prominence} "cheek_height_neg" {cheekbone_prominence} }}\n'
        f'\t\tgene_bs_cheek_width={{ "cheek_width_neg" {cheekbone_width} "cheek_width_neg" {cheekbone_width} }}\n'
        f'\t\tgene_bs_ear_angle={{ "ear_angle_pos" {g} "ear_angle_pos" {g} }}\n'
        f'\t\tgene_bs_ear_inner_shape={{ "ear_inner_shape_pos" {g} "ear_inner_shape_pos" {g} }}\n'
        f'\t\tgene_bs_ear_bend={{ "ear_both_bend_pos" {g} "ear_both_bend_pos" {g} }}\n'
        f'\t\tgene_bs_ear_outward={{ "ear_outward_pos" {ear_protrusion_val} "ear_outward_pos" {ear_protrusion_val} }}\n'
        f'\t\tgene_bs_ear_size={{ "ear_size_pos" {ear_size_val} "ear_size_pos" {ear_size_val} }}\n'
        f'\t\tgene_bs_eye_corner_depth={{ "eye_corner_depth_neg" {g} "eye_corner_depth_neg" {g} }}\n'
        f'\t\tgene_bs_eye_fold_shape={{ "eye_fold_shape_pos" {eye_fold_val} "eye_fold_shape_pos" {eye_fold_val} }}\n'
        f'\t\tgene_bs_eye_size={{ "eye_size_neg" {eye_size_val} "eye_size_neg" {eye_size_val} }}\n'
        f'\t\tgene_bs_eye_upper_lid_size={{ "eye_upper_lid_size_neg" {upper_lid_exposure} "eye_upper_lid_size_neg" {upper_lid_exposure} }}\n'
        f'\t\tgene_bs_forehead_brow_curve={{ "forehead_brow_curve_pos" {eyebrow_shape_val} "forehead_brow_curve_pos" {eyebrow_shape_val} }}\n'
        f'\t\tgene_bs_forehead_brow_forward={{ "forehead_brow_forward_pos" {g} "forehead_brow_forward_pos" {g} }}\n'
        f'\t\tgene_bs_forehead_brow_inner_height={{ "forehead_brow_inner_height_pos" {g} "forehead_brow_inner_height_pos" {g} }}\n'
        f'\t\tgene_bs_forehead_brow_outer_height={{ "forehead_brow_outer_height_pos" {g} "forehead_brow_outer_height_pos" {g} }}\n'
        f'\t\tgene_bs_forehead_brow_width={{ "forehead_brow_width_pos" {eyebrow_thickness} "forehead_brow_width_pos" {eyebrow_thickness} }}\n'
        f'\t\tgene_bs_jaw_def={{ "jaw_def_pos" {jaw_def_val} "jaw_def_pos" {jaw_def_val} }}\n'
        f'\t\tgene_bs_mouth_lower_lip_def={{ "mouth_lower_lip_def_pos" {lip_def} "mouth_lower_lip_def_pos" {lip_def} }}\n'
        f'\t\tgene_bs_mouth_lower_lip_full={{ "mouth_lower_lip_full_pos" {lower_lip_val} "mouth_lower_lip_full_pos" {lower_lip_val} }}\n'
        f'\t\tgene_bs_mouth_lower_lip_pad={{ "mouth_lower_lip_pad_pos" {g} "mouth_lower_lip_pad_pos" {g} }}\n'
        f'\t\tgene_bs_mouth_lower_lip_width={{ "mouth_lower_lip_width_pos" {g} "mouth_lower_lip_width_pos" {g} }}\n'
        f'\t\tgene_bs_mouth_philtrum_def={{ "mouth_philtrum_def_pos" {philtrum_depth_val} "mouth_philtrum_def_pos" {philtrum_depth_val} }}\n'
        f'\t\tgene_bs_mouth_philtrum_shape={{ "mouth_philtrum_shape_neg" {g} "mouth_philtrum_shape_neg" {g} }}\n'
        f'\t\tgene_bs_mouth_philtrum_width={{ "mouth_philtrum_width_pos" {philtrum_width_val} "mouth_philtrum_width_pos" {philtrum_width_val} }}\n'
        f'\t\tgene_bs_mouth_upper_lip_def={{ "mouth_upper_lip_def_pos" {lip_def} "mouth_upper_lip_def_pos" {lip_def} }}\n'
        f'\t\tgene_bs_mouth_upper_lip_full={{ "mouth_upper_lip_full_pos" {upper_lip_val} "mouth_upper_lip_full_pos" {upper_lip_val} }}\n'
        f'\t\tgene_bs_mouth_upper_lip_profile={{ "mouth_upper_lip_profile_neg" {g} "mouth_upper_lip_profile_neg" {g} }}\n'
        f'\t\tgene_bs_mouth_upper_lip_width={{ "mouth_upper_lip_width_neg" {g} "mouth_upper_lip_width_neg" {g} }}\n'
        f'\t\tgene_bs_nose_forward={{ "nose_forward_pos" {nose_forward_val} "nose_forward_pos" {nose_forward_val} }}\n'
        f'\t\tgene_bs_nose_height={{ "nose_height_neg" {g} "nose_height_neg" {g} }}\n'
        f'\t\tgene_bs_nose_length={{ "nose_length_pos" {nose_length} "nose_length_pos" {nose_length} }}\n'
        f'\t\tgene_bs_nose_nostril_height={{ "nose_nostril_height_pos" {g} "nose_nostril_height_pos" {g} }}\n'
        f'\t\tgene_bs_nose_nostril_width={{ "nose_nostril_width_neg" {nostril_width_val} "nose_nostril_width_neg" {nostril_width_val} }}\n'
        f'\t\tgene_bs_nose_profile={{ "nose_profile_neg" {nose_forward_val} "nose_profile_neg" {nose_forward_val} }}\n'
        f'\t\tgene_bs_nose_ridge_angle={{ "nose_ridge_angle_neg" {g} "nose_ridge_angle_neg" {g} }}\n'
        f'\t\tgene_bs_nose_ridge_width={{ "nose_ridge_width_pos" {nose_bridge_width} "nose_ridge_width_pos" {nose_bridge_width} }}\n'
        f'\t\tgene_bs_nose_size={{ "nose_size_pos" {nose_size} "nose_size_pos" {nose_size} }}\n'
        f'\t\tgene_bs_nose_tip_angle={{ "nose_tip_angle_pos" {nose_tip_angle} "nose_tip_angle_pos" {nose_tip_angle} }}\n'
        f'\t\tgene_bs_nose_tip_forward={{ "nose_tip_forward_neg" {g} "nose_tip_forward_neg" {g} }}\n'
        f'\t\tgene_bs_nose_tip_width={{ "nose_tip_width_pos" {nose_tip_width_val} "nose_tip_width_pos" {nose_tip_width_val} }}\n'
        f'\t\tface_detail_cheek_def={{ "cheek_def_02" {g} "cheek_def_02" {g} }}\n'
        f'\t\tface_detail_cheek_fat={{ "cheek_fat_02_pos" {cheek_fat_val} "cheek_fat_03_pos" {cheek_fat_val} }}\n'
        f'\t\tface_detail_eye_socket={{ "eye_socket_03" {g} "eye_socket_03" {g} }}\n'
        f'\t\tface_detail_nasolabial={{ "nasolabial_03" {g} "nasolabial_03" {g} }}\n'
        f'\t\tface_detail_nose_tip_def={{ "nose_tip_def" {g} "nose_tip_def" {g} }}\n'
        f'\t\tface_detail_temple_def={{ "temple_def" {g} "temple_def" {g} }}\n'
        f'\t\texpression_brow_wrinkles={{ "brow_wrinkles_04" {brow_wrinkles} "brow_wrinkles_04" {brow_wrinkles} }}\n'
        f'\t\texpression_eye_wrinkles={{ "eye_wrinkles_03" {eye_wrinkles} "eye_wrinkles_03" {eye_wrinkles} }}\n'
        f'\t\texpression_forehead_wrinkles={{ "forehead_wrinkles_01" {forehead_wrinkles} "forehead_wrinkles_01" {forehead_wrinkles} }}\n'
        f'\t\tcomplexion={{ "complexion_3" {g} "complexion_3" {g} }}\n'
        f'\t\tgene_height={{ "normal_height" {g} "normal_height" {g} }}\n'
        f'\t\tgene_age={{ "old_4" {age_val} "old_4" {age_val} }}\n'
        f'\t\tgene_eyebrows_shape={{ "far_spacing_low_thickness" {g} "far_spacing_low_thickness" {g} }}\n'
        f'\t\tgene_eyebrows_fullness={{ "layer_2_high_thickness" {hair_volume_val} "layer_2_high_thickness" {hair_volume_val} }}\n'
        f'\t\tgene_hair_type={{ "hair_straight" {hair_type_val} "hair_straight" {hair_type_val} }}\n'
        f'\t\tgene_bs_ear_lobe={{ "ear_lobe_fused" {ear_lobe_val} "ear_lobe_fused" {ear_lobe_val} }}\n'
        f'\t\teye_accessory={{ "normal_eyes" 255 "normal_eyes" 255 }}\n'
        f'\t\tteeth_accessory={{ "normal_teeth" 0 "normal_teeth" 0 }}\n'
        f'\t\teyelashes_accessory={{ "normal_eyelashes" 255 "normal_eyelashes" 255 }}\n'
        f'\t\thairstyles={{ "western_hairstyles_straight" 255 "all_hairstyles" 0 }}\n'
        f'\t}}\n'
        f'\toverride={{\n'
        f'\t\tportrait_modifier_overrides={{\n'
        f'\t\t}}\n'
        f'\t}}\n'
        f'\tentity={{ 0 0 }}\n}}'
    )
    return dna

def run_ollama(image_path: str, gender: str, model: str):
    try:
        with open(image_path, "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode()

        payload = {
            "model": model,
            "prompt": build_prompt(gender),
            "images": [img_b64],
            "stream": False,
            "options": {"temperature": 0.1, "num_predict": 500}
        }

        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )

        with urllib.request.urlopen(req, timeout=120) as resp:
            result = json.loads(resp.read().decode())

        raw = result.get("response", "")
        print("\n====== RAW OLLAMA OUTPUT ======")
        print(raw[:400])
        print("================================\n")

        analysis = parse_json_safe(raw)

        if not analysis.get("hair_color"):
            t = raw.lower()
            analysis["hair_color"] = "black" if "black hair" in t else "blonde" if "blonde" in t else "brown"
            analysis["eye_color"]  = "blue" if "blue" in t else "green" if "green" in t else "brown"
            analysis["skin_tone"]  = "light" if ("fair" in t or "light skin" in t) else "medium"

        dna = build_dna_from_analysis(analysis, gender)
        return True, analysis, dna

    except urllib.error.URLError:
        return False, {}, "Ollama not responding. Is it running? Run: ollama serve"
    except Exception as e:
        return False, {}, str(e)

def run_openrouter(image_path: str, gender: str):
    if not OPENROUTER_KEY:
        return False, {}, "OpenRouter API key missing. Set OPENROUTER_API_KEY in .env or Colab secrets."

    try:
        with open(image_path, "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode()

        payload = {
            "model": "openrouter/free",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": build_prompt(gender)},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{img_b64}"}}
                    ]
                }
            ],
            "temperature": 0.1,
            "max_tokens": 800
        }

        headers = {
            "Authorization": f"Bearer {OPENROUTER_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/ck3-dna-gen",
            "X-Title": "CK3 DNA Generator"
        }

        resp = requests.post("https://openrouter.ai/api/v1/chat/completions", json=payload, headers=headers, timeout=60)
        resp.raise_for_status()
        result = resp.json()

        raw = result["choices"][0]["message"]["content"]
        print("\n====== RAW OPENROUTER OUTPUT ======")
        print(raw[:400])
        print("================================\n")

        analysis = parse_json_safe(raw)

        if not analysis.get("hair_color"):
            t = raw.lower()
            analysis["hair_color"] = "black" if "black hair" in t else "blonde" if "blonde" in t else "brown"
            analysis["eye_color"]  = "blue" if "blue" in t else "green" if "green" in t else "brown"
            analysis["skin_tone"]  = "light" if ("fair" in t or "light skin" in t) else "medium"

        dna = build_dna_from_analysis(analysis, gender)
        return True, analysis, dna

    except requests.exceptions.HTTPError as e:
        return False, {}, f"OpenRouter HTTP {e.response.status_code}: {e.response.text}"
    except Exception as e:
        return False, {}, str(e)

def check_ollama():
    try:
        req = urllib.request.Request("http://localhost:11434/api/tags")
        with urllib.request.urlopen(req, timeout=5) as r:
            return True, json.loads(r.read())
    except:
        return False, {}

async def main(page: ft.Page):
    page.title = "CK3 DNA Generator"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = BG
    page.window.width = 980
    page.window.height = 820
    page.padding = 0

    provider_dropdown = ft.DropdownM2(
        value="ollama",
        options=[
            ft.dropdown.Option("ollama", "Ollama (Local)"),
            ft.dropdown.Option("openrouter", "OpenRouter (Cloud)"),
        ],
        bgcolor=CARD, color=TXT,
        border_color=BORDER, focused_border_color=ACCENT,
        width=260, height=45,
    )
    def on_provider_change(e):
        state.api_provider = e.control.value
        model_dropdown.visible = (e.control.value == "ollama")
        page.update()

    provider_dropdown.on_change = on_provider_change

    model_dropdown = ft.DropdownM2(
        value="llava",
        options=[
            ft.dropdown.Option("llava", "llava (recommended)"),
            ft.dropdown.Option("llava:13b", "llava:13b (more accurate)"),
            ft.dropdown.Option("llava:34b", "llava:34b (best quality)"),
            ft.dropdown.Option("moondream", "moondream (fastest)"),
        ],
        bgcolor=CARD, color=TXT,
        border_color=BORDER, focused_border_color=ACCENT,
        width=260, height=45,
    )
    model_dropdown.on_change = lambda e: setattr(state, "ollama_model", e.control.value)

    ollama_status = ft.Text("Checking Ollama...", color=MUTED, size=12)
    ollama_dot    = ft.Container(width=8, height=8, border_radius=4, bgcolor=WARN)

    img_display = ft.Image(src="placeholder", width=370, height=220,
                           fit="cover", border_radius=10, visible=False)
    img_ph = ft.Container(
        width=370, height=220, bgcolor=CARD, border_radius=10,
        content=ft.Column([
            ft.Icon(ft.Icons.PERSON, size=50, color=MUTED),
            ft.Text("No image", color=MUTED, size=12),
        ], alignment=ft.MainAxisAlignment.CENTER,
           horizontal_alignment=ft.CrossAxisAlignment.CENTER),
    )

    btn_female = ft.FilledButton("Female", width=115,
        style=ft.ButtonStyle(bgcolor=ACCENT, color="#0e0b08",
                             shape=ft.RoundedRectangleBorder(radius=3)),
        on_click=lambda e: set_gender("female"))
    btn_male = ft.FilledButton("Male", width=115,
        style=ft.ButtonStyle(bgcolor=CARD, color=TXT,
                             shape=ft.RoundedRectangleBorder(radius=3)),
        on_click=lambda e: set_gender("male"))

    gen_btn = ft.FilledButton("✦ Generate DNA", icon=ft.Icons.AUTO_AWESOME,
        style=ft.ButtonStyle(bgcolor=ACCENT2, color=TXT,
                             shape=ft.RoundedRectangleBorder(radius=3)),
        on_click=lambda e: threading.Thread(target=analysis_thread, daemon=True).start(),
        disabled=True)
    gen_status  = ft.Text("", color=MUTED, size=12)
    gen_spinner = ft.ProgressRing(width=18, height=18, stroke_width=2,
                                  color=ACCENT, visible=False)

    traits_wrap = ft.Row(wrap=True, spacing=6, run_spacing=6)
    dna_field = ft.TextField(
        multiline=True, min_lines=5, max_lines=10, read_only=True,
        bgcolor=CARD, border_color=BORDER, color=ACCENT,
        text_style=ft.TextStyle(size=11),
        hint_text="DNA code will appear here...",
        hint_style=ft.TextStyle(color=MUTED, size=11),
        expand=True,
    )

    async def copy_dna(e):
        if not state.dna_result:
            return
        try:
            # Try modern Flet clipboard first
            await page.set_clipboard_async(state.dna_result)
            copy_status.value = "Copied!"
            page.update()
            return
        except AttributeError:
            pass
        try:
            # Fallback to pyperclip
            if CLIPBOARD_AVAILABLE:
                pyperclip.copy(state.dna_result)
                copy_status.value = "Copied!"
            else:
                copy_status.value = "Copy failed (pyperclip for fallback)"
        except Exception as ex:
            copy_status.value = f"Copy failed: {ex}"
        page.update()

    copy_btn = ft.FilledButton("Copy DNA", icon=ft.Icons.COPY,
        style=ft.ButtonStyle(bgcolor=GOLD_DIM, color=TXT,
                             shape=ft.RoundedRectangleBorder(radius=3)),
        on_click=copy_dna, disabled=True)
    copy_status = ft.Text("", color=SUCCESS, size=12)

    async def pick_image(e):
        files = await ft.FilePicker().pick_files(
            dialog_title="Select image",
            allowed_extensions=["jpg", "jpeg", "png", "webp"],
        )
        if files:
            state.image_path = files[0].path
            img_display.src = state.image_path
            img_display.visible = True
            img_ph.visible = False
            gen_btn.disabled = False
            gen_status.value = ""
            page.update()

    def set_gender(g):
        state.gender = g
        btn_female.style.bgcolor = ACCENT if g == "female" else CARD
        btn_female.style.color   = "#0e0b08" if g == "female" else TXT
        btn_male.style.bgcolor   = ACCENT if g == "male" else CARD
        btn_male.style.color     = "#0e0b08" if g == "male" else TXT
        page.update()

    def check_ollama_status():
        ok, data = check_ollama()
        if ok:
            models = [m["name"] for m in data.get("models", [])]
            has_llava = any("llava" in m for m in models)
            ollama_dot.bgcolor = SUCCESS
            ollama_status.value = f"Ollama running — models: {', '.join(models) if models else 'none'}"
            if not has_llava:
                ollama_status.value += " ⚠ llava not installed, run: ollama pull llava"
                ollama_status.color = WARN
            else:
                ollama_status.color = SUCCESS
        else:
            ollama_dot.bgcolor = ACCENT
            ollama_status.value = "Ollama not detected — run: ollama serve"
            ollama_status.color = ACCENT
        page.update()

    def analysis_thread():
        img_path = state.image_path
        gender = state.gender
        provider = state.api_provider
        model = state.ollama_model

        gen_btn.disabled = True
        gen_spinner.visible = True
        gen_status.value = f"Sending image to {provider.capitalize()}..."
        gen_status.color = WARN
        traits_wrap.controls.clear()
        dna_field.value = ""
        copy_btn.disabled = True
        copy_status.value = ""
        page.update()

        if provider == "openrouter":
            ok, analysis, dna = run_openrouter(img_path, gender)
        else:
            ok, analysis, dna = run_ollama(img_path, gender, model)

        gen_spinner.visible = False

        if ok:
            state.dna_result = dna
            gen_status.value = "Done!"
            gen_status.color = SUCCESS

            labels = {
                "face_shape": "Face", "skin_tone": "Skin", "eye_color": "Eyes",
                "hair_color": "Hair", "hair_texture": "Texture", "hair_volume": "Volume",
                "forehead_height": "Forehead H", "forehead_width": "Forehead W",
                "forehead_angle": "F.Angle", "forehead_roundness": "F.Round",
                "brow_ridge_height": "Brow Ridge", "eyebrow_shape": "Brow Shape",
                "eyebrow_thickness": "Brow Thick", "eyebrow_distance": "Brow Dist",
                "eye_size": "Eye Size", "eye_distance": "Eye Dist", "eye_depth": "Eye Depth",
                "eye_angle": "Eye Angle", "eye_fold": "Eyelid", "eye_shape": "E.Shape",
                "upper_lid_exposure": "Up.Lid", "lower_lid_fullness": "Low.Lid",
                "cheekbone_prominence": "Cheek Prom", "cheekbone_width": "Cheek W",
                "cheekbone_forward": "Cheek Fw", "cheek_fat": "Cheek Fat",
                "nose_size": "Nose Size", "nose_length": "Nose Len", "nose_bridge_width": "Bridge W",
                "nose_tip_width": "Tip W", "nose_tip_angle": "Tip Angle", "nose_profile": "Profile",
                "nostril_width": "Nostril", "philtrum_depth": "Philtrum D", "philtrum_width": "Philtrum W",
                "lip_fullness": "Lip Full", "upper_lip_size": "Upper Lip", "lower_lip_size": "Lower Lip",
                "lip_width": "Lip Width", "lip_definition": "Lip Def",
                "chin_forward": "Chin Fw", "chin_height": "Chin H", "chin_width": "Chin W",
                "jaw_width": "Jaw W", "jaw_angle": "Jaw Angle", "jaw_definition": "Jaw Def",
                "ear_size": "Ear Size", "ear_protrusion": "Ear Prot", "ear_lobe": "Ear Lobe",
                "age_estimate": "Age",
            }
            for k in labels:
                val = analysis.get(k, None)
                if val is None or val == "":
                    continue
                display_val = str(val).replace("_", " ")
                traits_wrap.controls.append(
                    ft.Container(
                        content=ft.Column([
                            ft.Text(labels[k].upper(), size=9, color=MUTED),
                            ft.Text(display_val, size=13, color=ACCENT, weight=ft.FontWeight.W_600),
                        ], spacing=2, tight=True),
                        bgcolor=CARD,
                        border=ft.border.all(1, BORDER),
                        border_radius=3,
                        padding=ft.Padding(12, 8, 12, 8),
                    )
                )
            dna_field.value = dna
            copy_btn.disabled = False
        else:
            gen_status.value = f"Error: {dna}"
            gen_status.color = ACCENT2

        gen_btn.disabled = False
        page.update()

    threading.Thread(target=check_ollama_status, daemon=True).start()

    def card(content):
        return ft.Container(
            content=content, bgcolor=PANEL, border_radius=4, padding=16,
            border=ft.border.all(1, BORDER),
            shadow=ft.BoxShadow(blur_radius=8, color="#00000066", offset=ft.Offset(0, 2)),
        )
    def lbl(txt):
        return ft.Text(txt, size=10, color=ACCENT, weight=ft.FontWeight.W_700)

    header = ft.Container(
        content=ft.Column([
            ft.Row([
                ft.Icon(ft.Icons.CASTLE, color=ACCENT, size=22),
                ft.Text("CK3 DNA Generator", size=18, weight=ft.FontWeight.BOLD, color=TXT),
                ft.Container(
                    content=ft.Text("✦ PORTRAIT FORGE ✦", size=9, color=MUTED),
                    margin=ft.Margin(10, 0, 0, 0),
                ),
                ft.Container(expand=True),
                ft.Text("Ollama / OpenRouter", size=11, color=MUTED),
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER),
        ], spacing=0, tight=True),
        bgcolor=PANEL, padding=ft.Padding(20, 14, 20, 14),
        border=ft.Border.only(bottom=ft.BorderSide(1, ACCENT)),
    )

    left = ft.Container(width=420, padding=16, content=ft.Column([
        card(ft.Column([
            lbl("⚔ API PROVIDER"),
            ft.Container(height=8),
            provider_dropdown,
            ft.Container(height=10),
            lbl("⚙ MODEL (Ollama only)"),
            ft.Container(height=6),
            model_dropdown,
            ft.Container(height=10),
            ft.Row([ollama_dot, ollama_status], spacing=8, vertical_alignment=ft.CrossAxisAlignment.CENTER),
        ], spacing=0, tight=True)),

        ft.Container(height=12),

        card(ft.Column([
            lbl("🖼 REFERENCE IMAGE"),
            ft.Container(height=10),
            ft.Stack([img_ph, img_display]),
            ft.Container(height=10),
            ft.FilledButton("Load image", icon=ft.Icons.IMAGE,
                style=ft.ButtonStyle(bgcolor=CARD, color=TXT),
                on_click=pick_image, width=370),
            ft.Container(height=8),
            ft.Row([
                ft.Text("Gender:", color=MUTED, size=12, width=55),
                btn_female, btn_male,
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
            ft.Container(height=8),
            ft.Row([
                gen_btn, ft.Container(expand=True), gen_spinner, gen_status,
            ], vertical_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
        ], spacing=0, tight=True)),
    ], spacing=0))

    right = ft.Container(
        expand=True,
        padding=ft.Padding(0, 16, 16, 16),
        content=ft.Column([
            card(ft.Column([
                lbl("📜 DETECTED TRAITS"),
                ft.Container(height=10),
                ft.Container(
                    content=ft.Column([traits_wrap], scroll=ft.ScrollMode.AUTO),
                    height=180,
                ),
            ], spacing=0, tight=True)),
            ft.Container(height=12),
            card(ft.Column([
                lbl("🧬 DNA CODE — paste in CK3 Portrait Editor"),
                ft.Container(height=8),
                dna_field,
                ft.Container(height=8),
                ft.Row([copy_btn, copy_status], spacing=10, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                ft.Container(height=4),
                ft.Text("CK3 → Console (~) → portrait_editor → Paste Persistent DNA", size=11, color=MUTED),
            ], spacing=0, tight=True)),
        ], spacing=0),
    )

    page.add(ft.Column([
        header,
        ft.Row([left, right], expand=True, vertical_alignment=ft.CrossAxisAlignment.START),
    ], expand=True, spacing=0))

if __name__ == "__main__":
    ft.run(main)