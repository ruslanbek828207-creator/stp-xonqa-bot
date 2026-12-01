import asyncio
import logging
import math
import os
import sys
import pandas as pd
from aiohttp import web
from aiogram import Bot, Dispatcher, F, html
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Message,
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    CallbackQuery
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

TOKEN = os.getenv("BOT_TOKEN") or "9125362206:AAF4zONlkd5e81kfoZthNBTkwQ8TRa5-UQY"
dp = Dispatcher()

ADMIN_ID = 51975910
SECRET_PASSWORD = "3939"

authorized_users = set()

# Excel fayl nomlari
EXCEL_SPLITTERS = "2.3.1.6_Оборудование_сетей_ШПД_10.11.2026_12h12m40s.xlsx"
EXCEL_SUBSCRIBERS = "Xonqa.xlsx"
EXCEL_MARKAZ = "Markaz_Xonqa_1_1_1_dan_14_16_4_gacha.xlsx"
EXCEL_OLT_CANDIDATES = [
    "Tayanch OLT.xlsx",
    "Tayanch OLT_5.xlsx",
    "Tayanch OLT_4.xlsx",
    "Tayanch OLT_3.xlsx",
    "Tayanch OLT_2.xlsx",
]
EXCEL_TOMA_EQUIPMENT_CANDIDATES = [
    "Toma OLT_yangilangan_2.xlsx",
    "Toma OLT_yangilangan.xlsx",
    "Toma OLT.xlsx",
]
EXCEL_XONKOBOD_EQUIPMENT = "OLT_Xonkobod_tayyor.xlsx"
EXCEL_YOSH_KUCH_EQUIPMENT = "OLT Yosh kuch.xlsx"
EXCEL_NAVVOI_EQUIPMENT_CANDIDATES = [
    "Navoi_2.xlsx",
    "Navoi.xlsx",
]
EXCEL_MARKAZ2 = "Markaz 2.xlsx"
EXCEL_DURVADIK = "Durvadik.xlsx"
EXCEL_PAXTAKOR_CANDIDATES = [
    "OLT Paxtakor_3.xlsx",
    "OLT Paxtakor_2.xlsx",
    "OLT Paxtakor.xlsx",
]

# Qo‘shimcha OLT ro‘yxati (tugmalar uchun)
EXTRA_OLT_NAMES = [
    "Марказ",
    "Дурвадик",
    "Олажа",
    "Марказ2",
    "Нурафшон",
    "Навои",
    "Олтин сохил",
    "Пахтакор",
    "Дўстлик",
    "Дурман",
    "Хонкобод",
    "Ёш куч",
    "Туркистон",
    "Янги Турмуш",
    "Пахтагул",
]

# Har bir hudud / OLT uchun biriktirilgan montyorlar
ZONE_MONTYORS = {
    "markaz": "Шоназаров Достон Хайитбоевич",
    "tayanch": "Jumaniyazov Ruslan",
    "toma": "Jumaniyazov Ruslan",
    "xonkobod": "Юсупов Бобур Сапарбой ўғли",
    "yosh_kuch": "Юлдошов Кадамбой Атабоевич",
    "navoi": "Машарипов Али Валиевич",
    "durvadik": "Jumaniyazov Ruslan Рустамович",
    "paxtakor": "Iskandar Bobojonov",
    "markaz2": "Шоназаров Достон Хайитбоевич, Umar Xamdam",
}

splitters_list = []
subscribers_list = []

# Markaz OLT ma'lumotlari va montyori
markaz_olt_list = []
markaz_splitters_order = []
markaz_by_splitter = {}
markaz_montyor = ZONE_MONTYORS["markaz"]

# Tayanch OLT ma'lumotlari va montyori
tayanch_olt_list = []
tayanch_splitters_order = []
tayanch_by_splitter = {}
tayanch_montyor = ZONE_MONTYORS["tayanch"]

# TOMA OLT ma'lumotlari va montyori
toma_olt_list = []
toma_splitters_order = []
toma_by_splitter = {}
toma_equipment_list = []
toma_source_file = EXCEL_TOMA_EQUIPMENT_CANDIDATES[0]
toma_montyor = ZONE_MONTYORS["toma"]

# OLT Xonkobod uskunalari va montyori
xonkobod_equipment_list = []
xonkobod_montyor = ZONE_MONTYORS["xonkobod"]

# OLT Yosh kuch uskunalari va montyori
yosh_kuch_equipment_list = []
yosh_kuch_montyor = ZONE_MONTYORS["yosh_kuch"]

# OLT Navoi uskunalari va montyori
navoi_equipment_list = []
navoi_source_file = EXCEL_NAVVOI_EQUIPMENT_CANDIDATES[0]
navoi_montyor = ZONE_MONTYORS["navoi"]

# OLT Markaz 2 ma'lumotlari va montyori
markaz2_olt_list = []
markaz2_splitters_order = []
markaz2_by_splitter = {}
markaz2_scheme_list = []
markaz2_montyor = ZONE_MONTYORS["markaz2"]

# OLT Durvadik ma'lumotlari va montyori
durvadik_list = []
durvadik_montyor = ZONE_MONTYORS["durvadik"]

# OLT Paxtakor ma'lumotlari va montyori
paxtakor_list = []
paxtakor_olt_list = []
paxtakor_splitters_order = []
paxtakor_by_splitter = {}
paxtakor_source_file = EXCEL_PAXTAKOR_CANDIDATES[-1]
paxtakor_montyor = ZONE_MONTYORS["paxtakor"]


def clean_phone(val) -> str:
    if pd.isna(val):
        return "-"
    s = str(val).replace("\xa0", "").strip()
    if not s or s.lower() == "nan":
        return "-"
    try:
        return str(int(float(s)))
    except (ValueError, TypeError):
        return s


def pick_column(df: pd.DataFrame, candidates: list[str], fallback_idx: int | None = None) -> str | None:
    cols_map = {str(c).strip().lower(): c for c in df.columns}
    for cand in candidates:
        key = cand.strip().lower()
        if key in cols_map:
            return cols_map[key]
    for cand in candidates:
        key = cand.strip().lower()
        for col_low, orig_col in cols_map.items():
            if key in col_low:
                return orig_col
    if fallback_idx is not None and 0 <= fallback_idx < len(df.columns):
        return df.columns[fallback_idx]
    return None


def short_splitter_label(full_name: str, prefixes: list[str]) -> str:
    cleaned = full_name
    for p in prefixes:
        cleaned = cleaned.replace(p, "").strip()
    return cleaned if cleaned else full_name


def parse_olt_sheet(df_sheet: pd.DataFrame, default_montyor: str = "") -> tuple[list[dict], list[str], dict[str, list[dict]], str]:
    df_sheet = df_sheet.copy()
    detected_montyor = default_montyor

    row0_vals = [str(x).strip().lower() for x in df_sheet.iloc[0, :min(len(df_sheet.columns), 8)]] if len(df_sheet) > 0 else []
    if any(k in row0_vals for k in ("spllikter", "splitter", "сплиттер", "login")):
        new_cols = list(df_sheet.columns)
        for c_idx in range(min(len(new_cols), 8)):
            val_c = df_sheet.iloc[0, c_idx]
            if pd.notna(val_c) and str(val_c).strip():
                new_cols[c_idx] = str(val_c).strip()
        df_sheet.columns = new_cols
        df_sheet = df_sheet.iloc[1:].reset_index(drop=True)

    if len(df_sheet) > 0 and pd.isna(df_sheet.iloc[0, 0]):
        c1_str = str(df_sheet.iloc[0, 1]).strip() if len(df_sheet.columns) > 1 and pd.notna(df_sheet.iloc[0, 1]) else ""
        c2_str = str(df_sheet.iloc[0, 2]).strip() if len(df_sheet.columns) > 2 and pd.notna(df_sheet.iloc[0, 2]) else ""
        if c2_str and c1_str.lower() in ("olt paxtakor", "paxtakor", "tayanch olt", "toma olt", "markaz 2", "марказ2", "olt markaz", "markaz"):
            new_cols = list(df_sheet.columns)
            if len(new_cols) > 1:
                new_cols[1] = "Spllikter"
            if len(new_cols) > 2:
                new_cols[2] = "Login"
            if len(new_cols) > 3:
                new_cols[3] = "Manzil"
            if len(new_cols) > 4:
                new_cols[4] = "Telfon nomeri"
            if len(new_cols) > 5:
                new_cols[5] = "ip-telfon"
            if len(new_cols) > 6:
                new_cols[6] = "ip"
            df_sheet.columns = new_cols

    df_sheet.columns = [
        str(col).strip() if not str(col).startswith("Unnamed") else str(col)
        for col in df_sheet.columns
    ]

    port_col = df_sheet.columns[0]
    sp_col = "Spllikter" if "Spllikter" in df_sheet.columns else df_sheet.columns[1]
    login_col = "Login" if "Login" in df_sheet.columns else (df_sheet.columns[2] if len(df_sheet.columns) > 2 else None)
    addr_col = "Manzil" if "Manzil" in df_sheet.columns else (df_sheet.columns[3] if len(df_sheet.columns) > 3 else None)
    phone_col = "Telfon nomeri" if "Telfon nomeri" in df_sheet.columns else (df_sheet.columns[4] if len(df_sheet.columns) > 4 else None)
    ip_phone_col = "ip-telfon" if "ip-telfon" in df_sheet.columns else (df_sheet.columns[5] if len(df_sheet.columns) > 5 else None)
    ip_col = "ip" if "ip" in df_sheet.columns else (df_sheet.columns[6] if len(df_sheet.columns) > 6 else None)
    ls_col = pick_column(df_sheet, ["Лицевой счет", "Лицевой", "LS"], 7 if len(df_sheet.columns) > 7 else None)

    ports_out = []
    order_out = []
    by_sp_out = {}
    current_splitter = None

    for _, row in df_sheet.iterrows():
        port_raw = row.get(port_col)
        col1_val = row.get(sp_col)
        col2_val = row.get(login_col) if login_col else None
        address_val = row.get(addr_col) if addr_col else None
        phone_val = row.get(phone_col) if phone_col else None
        ip_phone_val = row.get(ip_phone_col) if ip_phone_col else None
        ip_val = row.get(ip_col) if ip_col else None
        ls_val = row.get(ls_col) if ls_col else None

        if pd.isna(port_raw):
            c1_s = " ".join(str(col1_val).split()) if pd.notna(col1_val) and str(col1_val).strip().lower() != "nan" else ""
            c2_s = " ".join(str(col2_val).split()) if pd.notna(col2_val) and str(col2_val).strip().lower() != "nan" else ""

            if c1_s.lower() in ("spllikter", "splitter", "сплиттер"):
                continue

            if c2_s and c1_s.lower() in ("olt paxtakor", "paxtakor", "tayanch olt", "toma olt", "markaz 2", "марказ2", "olt markaz", "markaz"):
                current_splitter = f"{c1_s} {c2_s}".strip()
            elif c1_s:
                current_splitter = c1_s
            else:
                current_splitter = None
                continue

            if current_splitter not in by_sp_out:
                order_out.append(current_splitter)
                by_sp_out[current_splitter] = []
            continue

        if not current_splitter:
            continue

        try:
            port_num = str(int(float(port_raw)))
        except (ValueError, TypeError):
            port_num = str(port_raw).strip()

        raw_fio = " ".join(str(col1_val).replace("\xa0", " ").split()) if pd.notna(col1_val) else ""
        fio_str = "Бўш порт" if raw_fio in ("", "\\", "nan") else raw_fio

        login_str = str(col2_val).strip() if pd.notna(col2_val) and str(col2_val).strip() not in ("", "nan") else "-"
        addr_str = " ".join(str(address_val).replace("\xa0", " ").split()) if pd.notna(address_val) and str(address_val).strip() not in ("", "nan") else "-"
        phone_str = clean_phone(phone_val)
        ip_phone_str = clean_phone(ip_phone_val)
        ip_str = str(ip_val).strip() if pd.notna(ip_val) and str(ip_val).strip() not in ("", "nan") else "-"
        ls_str = str(ls_val).strip() if pd.notna(ls_val) and str(ls_val).strip() not in ("", "nan") else "-"

        entry = {
            "splitter": current_splitter,
            "port": port_num,
            "client": fio_str,
            "login": login_str,
            "address": addr_str,
            "phone": phone_str,
            "ip_phone": ip_phone_str,
            "ip": ip_str,
            "ls": ls_str,
            "montyor": detected_montyor
        }
        ports_out.append(entry)
        by_sp_out[current_splitter].append(entry)

    return ports_out, order_out, by_sp_out, detected_montyor


# 1. Splitters bazasini o'qish
try:
    if os.path.exists(EXCEL_SPLITTERS):
        df_raw = pd.read_excel(EXCEL_SPLITTERS, skiprows=11)
        if len(df_raw) > 0:
            for _, row in df_raw.iterrows():
                num = str(row.iloc[2] if len(row) > 2 else '').strip()
                splitter_type = str(row.iloc[5] if len(row) > 5 else '').strip()
                model = str(row.iloc[6] if len(row) > 6 else '').strip()
                address = str(row.iloc[25] if len(row) > 25 else '').strip()
                town = str(row.iloc[31] if len(row) > 31 else '').strip()
                real_sn = str(row.iloc[35] if len(row) > 35 else '').strip()

                if num and num != 'nan':
                    splitters_list.append({
                        "number": num,
                        "splitter": splitter_type,
                        "model": model,
                        "address": address,
                        "town": town,
                        "real_sn": real_sn
                    })
        logging.info("Сплиттерлар юкланди: %s та", len(splitters_list))
except Exception as e:
    logging.error("Сплиттер файлини ўқишда хатолик: %s", e)

# 2. Abonentlar bazasini o'qish
try:
    if os.path.exists(EXCEL_SUBSCRIBERS):
        xls = pd.ExcelFile(EXCEL_SUBSCRIBERS)
        for sheet_name in xls.sheet_names:
            df_sub = pd.read_excel(EXCEL_SUBSCRIBERS, sheet_name=sheet_name)
            for _, row in df_sub.iterrows():
                client_name = str(row.get('CLIENT', '') or row.get('Client', '') or '').strip()
                login_val = str(row.get('Login', '') or row.get('login', '') or '').strip()
                phone_num = str(row.get('PHONE', '') or row.get('Phone', '') or '-').strip()
                msisdn_val = str(row.get('MSISDN', '') or '').strip()
                address_val = str(row.get('Прописка', '') or row.get('Address', '') or '-').strip()
                balance_val = str(row.get('Баланс', '') or row.get('Balance', '0')).strip()
                rate_plan = str(row.get('RATE_PLAN', '') or '-').strip()
                status_val = str(row.get('RT_LC_STATES', '') or '-').strip()

                if (client_name and client_name != 'nan') or (login_val and login_val != 'nan'):
                    subscribers_list.append({
                        "client": client_name if client_name != 'nan' else 'Номаълум',
                        "login": login_val if login_val != 'nan' else '-',
                        "phone": phone_num if phone_num != 'nan' else '-',
                        "msisdn": msisdn_val if msisdn_val != 'nan' else '-',
                        "address": address_val if address_val != 'nan' else '-',
                        "balance": balance_val if balance_val != 'nan' else '0',
                        "rate_plan": rate_plan if rate_plan != 'nan' else '-',
                        "status": status_val if status_val != 'nan' else '-'
                    })
        logging.info("Абонентлар базаси юкланди: %s та", len(subscribers_list))
except Exception as e:
    logging.error("Абонентлар файлини ўқишда хатолик: %s", e)

# 2b. Markaz_Xonqa_1_1_1_dan_14_16_4_gacha.xlsx ni o'qish
try:
    if os.path.exists(EXCEL_MARKAZ):
        xls_mkz = pd.ExcelFile(EXCEL_MARKAZ)
        for s_name in xls_mkz.sheet_names:
            df_mkz_raw = pd.read_excel(EXCEL_MARKAZ, sheet_name=s_name)
            m_ports, m_order, m_by_sp, _ = parse_olt_sheet(df_mkz_raw, default_montyor=markaz_montyor)
            markaz_olt_list.extend(m_ports)
            for sp in m_order:
                if sp not in markaz_splitters_order:
                    markaz_splitters_order.append(sp)
                markaz_by_splitter.setdefault(sp, []).extend(m_by_sp.get(sp, []))
        logging.info("%s юкланди: %s та сплиттер, %s та порт", EXCEL_MARKAZ, len(markaz_splitters_order), len(markaz_olt_list))
except Exception as e:
    logging.error("%s файлини ўқишда хатолик: %s", EXCEL_MARKAZ, e)

# 3. Tayanch OLT va TOMA OLT varaqlarini o'qish
try:
    olt_file = next((f for f in EXCEL_OLT_CANDIDATES if os.path.exists(f)), None)
    if olt_file:
        xls_olt = pd.ExcelFile(olt_file)
        sheet_names_clean = {name.strip(): name for name in xls_olt.sheet_names}

        if "Tayanch OLT" in sheet_names_clean:
            df_t_raw = pd.read_excel(olt_file, sheet_name=sheet_names_clean["Tayanch OLT"])
            tayanch_olt_list, tayanch_splitters_order, tayanch_by_splitter, _ = parse_olt_sheet(
                df_t_raw, default_montyor=tayanch_montyor
            )
            logging.info("Tayanch OLT юкланди: %s та сплиттер, %s та порт", len(tayanch_splitters_order), len(tayanch_olt_list))

        if "TOMA OLT" in sheet_names_clean:
            df_m_raw = pd.read_excel(olt_file, sheet_name=sheet_names_clean["TOMA OLT"])
            toma_olt_list, toma_splitters_order, toma_by_splitter, _ = parse_olt_sheet(
                df_m_raw, default_montyor=toma_montyor
            )
            logging.info("TOMA OLT портлари юкланди: %s та сплиттер, %s та порт", len(toma_splitters_order), len(toma_olt_list))
except Exception as e:
    logging.error("OLT файлини ўқишда хатолик: %s", e)

# 3b. Toma OLT uskunalarini o'qish
try:
    toma_eq_file = next((f for f in EXCEL_TOMA_EQUIPMENT_CANDIDATES if os.path.exists(f)), None)
    if toma_eq_file:
        toma_source_file = toma_eq_file
        xls_teq = pd.ExcelFile(toma_eq_file)
        for s_name in xls_teq.sheet_names:
            df_teq = pd.read_excel(toma_eq_file, sheet_name=s_name)
            set_col = pick_column(df_teq, ["Set", "Hudud", "Set / Hudud"], 0)
            num_col = pick_column(df_teq, ["Nomer oborud.", "Kod / Port", "Kod porta", "Nomer"], 1)
            addr_col = pick_column(df_teq, ["Adres ustanovki", "Uy manzili", "Manzil", "Adres"], 2)
            ser_col = pick_column(df_teq, ["Seriyniy nomer", "Serial", "S/N"], None)

            for _, row in df_teq.iterrows():
                set_name = " ".join(str(row.get(set_col, "") if set_col else "").replace("\xa0", " ").split())
                eq_num = " ".join(str(row.get(num_col, "") if num_col else "").replace("\xa0", " ").split())
                addr = " ".join(str(row.get(addr_col, "") if addr_col else "").replace("\xa0", " ").split())
                serial = " ".join(str(row.get(ser_col, "") if ser_col else "").replace("\xa0", " ").split())

                if set_name.upper() == "JAMI OBYEKTLAR":
                    continue
                if eq_num and eq_num.lower() != "nan":
                    toma_equipment_list.append({
                        "set": set_name if set_name and set_name.lower() != "nan" else "OLT (Tomo)",
                        "number": eq_num,
                        "address": addr if addr and addr.lower() != "nan" else "-",
                        "serial": serial if serial and serial.lower() != "nan" else "-",
                        "montyor": toma_montyor
                    })
        logging.info("%s юкланди: %s та", toma_eq_file, len(toma_equipment_list))
except Exception as e:
    logging.error("Toma OLT файлини ўқишда хатолик: %s", e)

# 3c. OLT_Xonkobod_tayyor.xlsx uskunalarini o'qish
try:
    if os.path.exists(EXCEL_XONKOBOD_EQUIPMENT):
        xls_xeq = pd.ExcelFile(EXCEL_XONKOBOD_EQUIPMENT)
        for s_name in xls_xeq.sheet_names:
            df_xeq = pd.read_excel(EXCEL_XONKOBOD_EQUIPMENT, sheet_name=s_name)
            for _, row in df_xeq.iterrows():
                set_name = " ".join(str(row.get("Set", "") or "").replace("\xa0", " ").split())
                eq_num = " ".join(str(row.get("Nomer oborud.", "") or "").replace("\xa0", " ").split())
                addr = " ".join(str(row.get("Adres ustanovki", "") or "").replace("\xa0", " ").split())
                serial = " ".join(str(row.get("Seriyniy nomer", "") or "").replace("\xa0", " ").split())

                if eq_num and eq_num.lower() != "nan":
                    xonkobod_equipment_list.append({
                        "set": set_name if set_name and set_name.lower() != "nan" else "OLT Xonkobod",
                        "number": eq_num,
                        "address": addr if addr and addr.lower() != "nan" else "-",
                        "serial": serial if serial and serial.lower() != "nan" else "-",
                        "montyor": xonkobod_montyor
                    })
        logging.info("OLT_Xonkobod_tayyor.xlsx юкланди: %s та", len(xonkobod_equipment_list))
except Exception as e:
    logging.error("OLT_Xonkobod_tayyor.xlsx файлини ўқишда хатолик: %s", e)

# 3d. OLT Yosh kuch.xlsx uskunalarini o'qish
try:
    if os.path.exists(EXCEL_YOSH_KUCH_EQUIPMENT):
        xls_yk = pd.ExcelFile(EXCEL_YOSH_KUCH_EQUIPMENT)
        for s_name in xls_yk.sheet_names:
            df_yk = pd.read_excel(EXCEL_YOSH_KUCH_EQUIPMENT, skiprows=2, sheet_name=s_name)
            for _, row in df_yk.iterrows():
                set_name = " ".join(str(row.get("Set", "") or "").replace("\xa0", " ").split())
                port_code = " ".join(str(row.get("Kod porta", "") or "").replace("\xa0", " ").split())
                street = " ".join(str(row.get("Ko‘cha", "") or row.get("Ko'cha", "") or "").replace("\xa0", " ").split())
                addr = " ".join(str(row.get("Adres ustanovki", "") or "").replace("\xa0", " ").split())

                if set_name.upper() == "JAMI OBYEKTLAR":
                    continue
                if port_code and port_code.lower() != "nan":
                    yosh_kuch_equipment_list.append({
                        "set": set_name if set_name and set_name.lower() != "nan" else "OLT Yosh kuch",
                        "number": port_code,
                        "street": street if street and street.lower() != "nan" else "-",
                        "address": addr if addr and addr.lower() != "nan" else "-",
                        "montyor": yosh_kuch_montyor
                    })
        logging.info("OLT Yosh kuch.xlsx юкланди: %s та", len(yosh_kuch_equipment_list))
except Exception as e:
    logging.error("OLT Yosh kuch.xlsx файлини ўқишда хатолик: %s", e)

# 3e. Navoi uskunalarini o'qish
try:
    nav_eq_file = next((f for f in EXCEL_NAVVOI_EQUIPMENT_CANDIDATES if os.path.exists(f)), None)
    if nav_eq_file:
        navoi_source_file = nav_eq_file
        xls_nav = pd.ExcelFile(nav_eq_file)
        for s_name in xls_nav.sheet_names:
            df_nav = pd.read_excel(nav_eq_file, sheet_name=s_name)
            code_col = pick_column(df_nav, ["Kod / Port", "Kod porta", "Nomer oborud.", "Kod"], 0)
            rep_col = pick_column(df_nav, ["Kod / Port (Takror)", "Takror"], None)
            hudud_col = pick_column(df_nav, ["Set / Hudud", "Set", "Hudud"], 2)
            addr_col = pick_column(df_nav, ["Uy manzili", "Adres ustanovki", "Manzil", "Adres"], 3)

            for _, row in df_nav.iterrows():
                code_port = " ".join(str(row.get(code_col, "") if code_col else "").replace("\xa0", " ").split())
                repeat_code = " ".join(str(row.get(rep_col, "") if rep_col else "").replace("\xa0", " ").split())
                hudud = " ".join(str(row.get(hudud_col, "") if hudud_col else "").replace("\xa0", " ").split())
                addr = " ".join(str(row.get(addr_col, "") if addr_col else "").replace("\xa0", " ").split())

                if code_port.upper() == "JAMI OBYEKTLAR":
                    continue
                if code_port and code_port.lower() != "nan":
                    navoi_equipment_list.append({
                        "set": hudud if hudud and hudud.lower() != "nan" else "(Navoi)",
                        "number": code_port,
                        "repeat_code": repeat_code if repeat_code and repeat_code.lower() != "nan" else "-",
                        "address": addr if addr and addr.lower() != "nan" else "-",
                        "montyor": navoi_montyor
                    })
        logging.info("%s юкланди: %s та", nav_eq_file, len(navoi_equipment_list))
except Exception as e:
    logging.error("Navoi файлини ўқишда хатолик: %s", e)

# 3f. Markaz 2.xlsx ma'lumotlarini o'qish
try:
    if os.path.exists(EXCEL_MARKAZ2):
        xls_m2 = pd.ExcelFile(EXCEL_MARKAZ2)
        m2_sheets = {name.strip(): name for name in xls_m2.sheet_names}

        if "Markaz 2 splitter" in m2_sheets:
            df_m2_sp = pd.read_excel(EXCEL_MARKAZ2, sheet_name=m2_sheets["Markaz 2 splitter"])
            markaz2_olt_list, markaz2_splitters_order, markaz2_by_splitter, _ = parse_olt_sheet(
                df_m2_sp, default_montyor=markaz2_montyor
            )
            for p in markaz2_olt_list:
                p["montyor"] = markaz2_montyor
            logging.info("Markaz 2 splitter юкланди: %s та сплиттер, %s та порт", len(markaz2_splitters_order), len(markaz2_olt_list))

        if "Markaz 2" in m2_sheets:
            df_m2_main = pd.read_excel(EXCEL_MARKAZ2, sheet_name=m2_sheets["Markaz 2"])
            for _, row in df_m2_main.iterrows():
                set_val = " ".join(str(row.get("Set", "") or "").replace("\xa0", " ").split())
                sp_single = " ".join(str(row.get("Splitter (Bittadan)", "") or "").replace("\xa0", " ").split())
                orks_os = " ".join(str(row.get("ORKS / OS", "") or "").replace("\xa0", " ").split())
                sp_ur = " ".join(str(row.get("Splitter-UR", "") or "").replace("\xa0", " ").split())
                port_1xn = " ".join(str(row.get("Port / 1xN", "") or "").replace("\xa0", " ").split())
                addr_val = " ".join(str(row.get("Uy manzili", "") or "").replace("\xa0", " ").split())

                if any(v and v.lower() != "nan" for v in (sp_single, orks_os, sp_ur, port_1xn, addr_val)):
                    markaz2_scheme_list.append({
                        "set": set_val if set_val and set_val.lower() != "nan" else "Markaz 2",
                        "splitter_single": sp_single if sp_single and sp_single.lower() != "nan" else "-",
                        "orks_os": orks_os if orks_os and orks_os.lower() != "nan" else "-",
                        "splitter_ur": sp_ur if sp_ur and sp_ur.lower() != "nan" else "-",
                        "port_1xn": port_1xn if port_1xn and port_1xn.lower() != "nan" else "-",
                        "address": addr_val if addr_val and addr_val.lower() != "nan" else "-",
                    })
            logging.info("Markaz 2 схемаси юкланди: %s та ёзув", len(markaz2_scheme_list))
except Exception as e:
    logging.error("Markaz 2.xlsx файлини ўқишда хатолик: %s", e)

# 3g. Durvadik.xlsx ma'lumotlarini o'qish
try:
    if os.path.exists(EXCEL_DURVADIK):
        xls_durv = pd.ExcelFile(EXCEL_DURVADIK)
        for s_name in xls_durv.sheet_names:
            df_durv = pd.read_excel(EXCEL_DURVADIK, sheet_name=s_name)
            tr_col = pick_column(df_durv, ["T/r", "№", "Nomer"], 0)
            set_col = pick_column(df_durv, ["Set", "Hudud"], 1)
            sp_col = pick_column(df_durv, ["Splitter (Bittadan)", "Splitter", "Spllikter", "Kod / Port"], 2)
            addr_col = pick_column(df_durv, ["Uy manzili", "Manzil", "Adres ustanovki"], 3)

            for _, row in df_durv.iterrows():
                tr_raw = row.get(tr_col) if tr_col else None
                tr_val = "-"
                if pd.notna(tr_raw) and str(tr_raw).strip() and str(tr_raw).strip().lower() != "nan":
                    try:
                        tr_val = str(int(float(tr_raw)))
                    except (ValueError, TypeError):
                        tr_val = " ".join(str(tr_raw).replace("\xa0", " ").split())

                set_val = " ".join(str(row.get(set_col, "") if set_col else "").replace("\xa0", " ").split())
                sp_val = " ".join(str(row.get(sp_col, "") if sp_col else "").replace("\xa0", " ").split())
                addr_val = " ".join(str(row.get(addr_col, "") if addr_col else "").replace("\xa0", " ").split())

                if sp_val and sp_val.lower() != "nan":
                    durvadik_list.append({
                        "tr": tr_val,
                        "set": set_val if set_val and set_val.lower() != "nan" else "(Durvadik)",
                        "number": sp_val,
                        "address": addr_val if addr_val and addr_val.lower() != "nan" else "-",
                        "montyor": durvadik_montyor
                    })
        logging.info("Durvadik.xlsx юкланди: %s та", len(durvadik_list))
except Exception as e:
    logging.error("Durvadik.xlsx файлини ўқишда хатолик: %s", e)

# 3h. OLT Paxtakor ma'lumotlarini o'qish ("OLT Paxtakor" va "Splitter" varaqlari)
try:
    paxt_eq_file = next((f for f in EXCEL_PAXTAKOR_CANDIDATES if os.path.exists(f)), None)
    if paxt_eq_file:
        paxtakor_source_file = paxt_eq_file
        xls_paxt = pd.ExcelFile(paxt_eq_file)
        paxt_sheets = {name.strip().lower(): name for name in xls_paxt.sheet_names}

        if "splitter" in paxt_sheets:
            df_paxt_sp = pd.read_excel(paxt_eq_file, sheet_name=paxt_sheets["splitter"])
            paxtakor_olt_list, paxtakor_splitters_order, paxtakor_by_splitter, _ = parse_olt_sheet(
                df_paxt_sp, default_montyor=paxtakor_montyor
            )
            for p in paxtakor_olt_list:
                p["montyor"] = paxtakor_montyor
            logging.info("%s [Splitter] юкланди: %s та сплиттер, %s та порт", paxt_eq_file, len(paxtakor_splitters_order), len(paxtakor_olt_list))

        main_sheet_key = next((k for k in paxt_sheets if k != "splitter"), None)
        if main_sheet_key:
            df_paxt = pd.read_excel(paxt_eq_file, sheet_name=paxt_sheets[main_sheet_key])
            tr_col = pick_column(df_paxt, ["T/r", "№", "Nomer"], 0)
            set_col = pick_column(df_paxt, ["Set", "Hudud"], 1)
            sp_col = pick_column(df_paxt, ["Splitter (Bittadan)", "Splitter", "Spllikter", "Kod / Port"], 2)
            addr_col = pick_column(df_paxt, ["Uy manzili", "Manzil", "Adres ustanovki"], 3)

            for _, row in df_paxt.iterrows():
                tr_raw = row.get(tr_col) if tr_col else None
                tr_val = "-"
                if pd.notna(tr_raw) and str(tr_raw).strip() and str(tr_raw).strip().lower() != "nan":
                    try:
                        tr_val = str(int(float(tr_raw)))
                    except (ValueError, TypeError):
                        tr_val = " ".join(str(tr_raw).replace("\xa0", " ").split())

                set_val = " ".join(str(row.get(set_col, "") if set_col else "").replace("\xa0", " ").split())
                sp_val = " ".join(str(row.get(sp_col, "") if sp_col else "").replace("\xa0", " ").split())
                addr_val = " ".join(str(row.get(addr_col, "") if addr_col else "").replace("\xa0", " ").split())

                if sp_val and sp_val.lower() != "nan":
                    paxtakor_list.append({
                        "tr": tr_val,
                        "set": set_val if set_val and set_val.lower() != "nan" else "OLT Paxtakor",
                        "number": sp_val,
                        "address": addr_val if addr_val and addr_val.lower() != "nan" else "-",
                        "montyor": paxtakor_montyor
                    })
            logging.info("%s [%s] юкланди: %s та", paxt_eq_file, paxt_sheets[main_sheet_key], len(paxtakor_list))
except Exception as e:
    logging.error("OLT Paxtakor файлини ўқишда хатолик: %s", e)

ELECTRICIANS_DATA = {
    "elect_1": {"name": "Шоназаров Достон Хайитбоевич", "phone": "+998995054885", "zone": "Хонқа тумани, Марказий МФЙ (OLT Марказ / Марказ2)", "task": "Оптик тармоқларни тортиш, сварка қилиш ва абонентларни улаш."},
    "elect_2": {"name": "Отабоев Рамзиддин Рахматилло угли", "phone": "+998995603938", "zone": "Хонқа тумани, Пахтакор МФЙ", "task": "Бетон столбаларда ишлаш, drop кабель тортиш ва роутерларни созлаш."},
    "elect_3": {"name": "Юсупов Бобур Сапарбой ўғли", "phone": "+998995601312", "zone": "Хонқа тумани, Тинчлик МФЙ (OLT Xonkobod)", "task": "1х16 сплиттерларда сигнални текшириш ва носозликларни бартараф этиш."},
    "elect_4": {"name": "Каримов Илхом Машарипович", "phone": "+998995606399", "zone": "Хонқа тумани, Гулистон МФЙ", "task": "Интернет линияларини таъмирлаш ва абонентлар мурожаатлари билан ишлаш."},
    "elect_6": {"name": "Жуманиёзов Жўшқин Шоназарович", "phone": "+998995608636", "zone": "Хонқа тумани, Бўстон МФЙ", "task": "ZTE ва TP-Link роутерларини созлаш, интернет тармоқларини тест қилиш."},
    "elect_7": {"name": "Атажанов Рустам Комоладдинович", "phone": "+998992797072", "zone": "Хонқа тумани, Истиқлол МФЙ", "task": "Янги абонентларни тармоққа улаш ва шартнома масалалари."},
    "elect_8": {"name": "Каримов Заир Авезметович", "phone": "+998995601310", "zone": "Хонқа тумани, Оқолтин МФЙ", "task": "Столбаларга чиқиш, ҳаво линияларини монтаж қилиш."},
    "elect_9": {"name": "Бабажанов Искандар Сапарбекович", "phone": "+998995603005", "zone": "Хонқа тумани, Қоратепа МФЙ (OLT Пахтакор)", "task": "Магистрал оптик тармоқларга хизмат кўрсатиш."},
    "elect_10": {"name": "Каримов Дониёр Хаджибоевич", "phone": "+998995603171", "zone": "Хонқа тумани, Шихрезван МФЙ", "task": "Абонентлар уйига интернет кабелларини тортиш ва улаш."},
    "elect_11": {"name": "Жуманиёзов Руслан Рустамович", "phone": "+998995603937", "zone": "Хонқа тумани (Tayanch OLT / TOMA OLT / OLT Дурвадик)", "task": "Техник ёрдам, тармоқ мониторинги, OSS портал ва бот бошқаруви."},
    "elect_12": {"name": "Саидов Хушнуд Матяқубович", "phone": "+998992797071", "zone": "Хонқа тумани, Ҳаётобод МФЙ", "task": "Оптик сварка ишлари ва таъмирлаш."},
    "elect_13": {"name": "Жаббаров Хамдам Рустамович", "phone": "+998995603936", "zone": "Хонқа тумани, Сарқипчоқ МФЙ (OLT Марказ2)", "task": "Авария ҳолатларини бартараф этиш ва тушган аризалар билан ишлаш."},
    "elect_14": {"name": "Хаитов Хаитбай Шоназарович", "phone": "+998995603934", "zone": "Хонқа тумани, Қипчоқ МФЙ", "task": "Интернет тармоқларини кенгайтириш ва янги нуқталарни улаш."},
    "elect_15": {"name": "Саидов Умарбек Шавкатович", "phone": "+998995603002", "zone": "Хонқа тумани, Заркент МФЙ", "task": "Сплиттерлар ва тақсимот қутиларини назорат қилиш."},
    "elect_16": {"name": "Эгамов Азизбек Озод угли", "phone": "+998977929525", "zone": "Хонқа тумани, Чармгар МФЙ", "task": "Абонент моделларини созлаш ва техник ёрдам кўрсатиш."},
    "elect_17": {"name": "Якубов Жасурбек Ахмеджонович", "phone": "+998995606787", "zone": "Хонқа тумани, Янги ҳаёт МФЙ", "task": "Оптик кабель узилишларини тезкор бартараф этиш."},
    "elect_18": {"name": "Машарипов Али Валиевич", "phone": "+998995603931", "zone": "Хонқа тумани, Дўстлик МФЙ (OLT Навои)", "task": "Тармоқ қурилмаларини ўрнатиш ва созлаш."},
    "elect_19": {"name": "Ваисов Рустам Юсуфбоевич", "phone": "+998995603935", "zone": "Хонқа тумани, Меҳнатобод МФЙ", "task": "Абонентларга сифатли интернет улаш ва линияларни текшириш."},
    "elect_20": {"name": "Юлдошов Кадамбой Атабоевич", "phone": "+998995603007", "zone": "Хонқа тумани, Олмазор МФЙ (OLT Ёш куч)", "task": "Электр ва оптик тармоқларда профилактика ишлари."},
}


def build_main_keyboard() -> ReplyKeyboardMarkup:
    rows = [
        [
            KeyboardButton(text="🌐 Интернет тарифлари"),
            KeyboardButton(text="🔍 Абонент ва сплиттер қидириш")
        ],
        [
            KeyboardButton(text="🏢 Markaz OLT"),
            KeyboardButton(text="🔌 Tayanch OLT"),
            KeyboardButton(text="📡 TOMA")
        ],
        [
            KeyboardButton(text="👷 Электрамонтёрлар")
        ]
    ]
    for i in range(0, len(EXTRA_OLT_NAMES), 2):
        pair = [KeyboardButton(text=f"🏢 OLT {EXTRA_OLT_NAMES[i]}")]
        if i + 1 < len(EXTRA_OLT_NAMES):
            pair.append(KeyboardButton(text=f"🏢 OLT {EXTRA_OLT_NAMES[i + 1]}"))
        rows.append(pair)
    return ReplyKeyboardMarkup(keyboard=rows, resize_keyboard=True)


keyboard = build_main_keyboard()
EXTRA_OLT_BUTTON_MAP = {f"🏢 OLT {name}": name for name in EXTRA_OLT_NAMES}


def build_electricians_keyboard() -> InlineKeyboardMarkup:
    rows = []
    for key, info in ELECTRICIANS_DATA.items():
        rows.append([InlineKeyboardButton(text=f"👷 {info['name']}", callback_data=key)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_olt_page_keyboard(
    splitters_order: list[str],
    by_splitter: dict[str, list[dict]],
    prefixes: list[str],
    cb_prefix: str,
    page: int,
    page_size: int = 20
) -> InlineKeyboardMarkup:
    total_items = len(splitters_order)
    total_pages = max(1, math.ceil(total_items / page_size))
    page = max(0, min(page, total_pages - 1))

    start_idx = page * page_size
    end_idx = min(start_idx + page_size, total_items)

    rows = []
    row = []
    for idx in range(start_idx, end_idx):
        sp_name = splitters_order[idx]
        ports = by_splitter.get(sp_name, [])
        short_lbl = short_splitter_label(sp_name, prefixes)
        if ports:
            busy_cnt = sum(1 for p in ports if p["client"] != "Бўш порт")
            label = f"{short_lbl} ({busy_cnt}/{len(ports)})"
        else:
            label = short_lbl
        row.append(InlineKeyboardButton(text=label[:32], callback_data=f"{cb_prefix}_sp_{idx}_{page}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)

    nav_row = []
    if page > 0:
        nav_row.append(InlineKeyboardButton(text="⬅️ Олдинги", callback_data=f"{cb_prefix}_pg_{page - 1}"))
    nav_row.append(InlineKeyboardButton(text=f"📄 {page + 1}/{total_pages}", callback_data=f"{cb_prefix}_noop"))
    if page < total_pages - 1:
        nav_row.append(InlineKeyboardButton(text="Кейинги ➡️", callback_data=f"{cb_prefix}_pg_{page + 1}"))
    rows.append(nav_row)

    return InlineKeyboardMarkup(inline_keyboard=rows)


def format_splitter_ports_text(splitter_name: str, by_splitter: dict[str, list[dict]], montyor: str = "") -> str:
    ports = by_splitter.get(splitter_name, [])
    busy_cnt = sum(1 for p in ports if p["client"] != "Бўш порт")
    free_cnt = len(ports) - busy_cnt

    lines = [f"🔌 <b>{html.quote(splitter_name)}</b>"]
    if montyor:
        lines.append(f"👷 Участка монтёри: <b>{html.quote(montyor)}</b>")
    lines.append(f"📊 Портлар: <b>{busy_cnt} банд</b> / <b>{free_cnt} бўш</b> (Жами: {len(ports)} та)\n")

    for p in ports:
        if p["client"] == "Бўш порт":
            lines.append(f"<b>{html.quote(p['port'])}-порт:</b> ⚪ <i>Бўш порт</i>")
        else:
            extra = []
            if p.get("ls") and p["ls"] != "-":
                extra.append(f"Л/С: <code>{html.quote(p['ls'])}</code>")
            if p["ip_phone"] != "-":
                extra.append(f"IP-тел: {html.quote(p['ip_phone'])}")
            if p["ip"] != "-":
                extra.append(f"IP: <code>{html.quote(p['ip'])}</code>")
            extra_str = f" | {' | '.join(extra)}" if extra else ""

            lines.append(
                f"<b>{html.quote(p['port'])}-порт:</b> 🟢 <b>{html.quote(p['client'])}</b>\n"
                f"   🔑 Логин: <code>{html.quote(p['login'])}</code> | 📞 Тел: {html.quote(p['phone'])}{extra_str}\n"
                f"   🏠 Манзил: {html.quote(p['address'])}"
            )

    return "\n".join(lines)


def format_extra_olt_summary(olt_name: str) -> str:
    kw = olt_name.lower().strip()
    all_ports = markaz_olt_list + tayanch_olt_list + toma_olt_list + markaz2_olt_list + paxtakor_olt_list
    matched_ports = [
        p for p in all_ports
        if kw in f"{p['splitter']} {p['client']} {p['login']} {p['address']} {p.get('ls', '')}".lower()
    ]
    matched_splitters = [
        s for s in splitters_list
        if kw in f"{s['number']} {s['splitter']} {s['model']} {s['address']} {s['town']} {s['real_sn']}".lower()
    ]

    extra_zone_rows = []
    if kw in ("марказ", "markaz"):
        busy_mkz = sum(1 for x in markaz_olt_list if x["client"] != "Бўш порт")
        extra_zone_rows.append(
            f"📊 Markaz OLT: <b>{len(markaz_splitters_order)}</b> та сплиттер, <b>{busy_mkz}/{len(markaz_olt_list)}</b> порт банд"
        )
    elif kw in ("хонкобод", "xonkobod"):
        extra_zone_rows = [
            f"• <b>{html.quote(e['number'])}</b> ({html.quote(e['set'])}) — {html.quote(e['address'])} | S/N: <code>{html.quote(e['serial'])}</code>"
            for e in xonkobod_equipment_list[:6]
        ]
    elif kw in ("ёш куч", "yosh kuch", "yoshkuch"):
        extra_zone_rows = [
            f"• <b>{html.quote(e['number'])}</b> ({html.quote(e['set'])}) — {html.quote(e['address'])} (Кўча: {html.quote(e['street'])})"
            for e in yosh_kuch_equipment_list[:6]
        ]
    elif kw in ("навои", "navoi"):
        extra_zone_rows = [
            f"• <b>{html.quote(e['number'])}</b> ({html.quote(e['set'])}) — {html.quote(e['address'])}"
            for e in navoi_equipment_list[:6]
        ]
    elif kw in ("дурвадик", "durvadik"):
        extra_zone_rows = [
            f"• <b>{html.quote(e['number'])}</b> ({html.quote(e['set'])}) — {html.quote(e['address'])}"
            for e in durvadik_list[:6]
        ]
    elif kw in ("пахтакор", "paxtakor"):
        extra_zone_rows = [
            f"• <b>{html.quote(e['number'])}</b> ({html.quote(e['set'])}) — {html.quote(e['address'])}"
            for e in paxtakor_list[:6]
        ]
    elif kw in ("марказ2", "марказ 2", "markaz2", "markaz 2"):
        extra_zone_rows = [
            f"• <b>{html.quote(e['splitter_single'])}</b> / <b>{html.quote(e['splitter_ur'])}</b> ({html.quote(e['port_1xn'])}) — {html.quote(e['address'])}"
            for e in markaz2_scheme_list[:6]
        ]

    lines = [f"🏢 <b>OLT: {html.quote(olt_name)}</b>"]
    if matched_ports:
        lines.append(f"🔌 OLT портларда топилди: <b>{len(matched_ports)} та</b>\n")
        for item in matched_ports[:8]:
            lines.append(
                f"🏷 <b>{html.quote(item['splitter'])}</b> (Порт: {html.quote(item['port'])}) — <b>{html.quote(item['client'])}</b>\n"
                f"   🔑 Логин: <code>{html.quote(item['login'])}</code> | 📞 Тел: {html.quote(item['phone'])}\n"
                f"   🏠 Манзил: {html.quote(item['address'])}"
            )
    if extra_zone_rows:
        lines.append("\n📡 Маълумот:\n" + "\n".join(extra_zone_rows))
    if matched_splitters:
        lines.append(f"\n⚡ Сплиттерлар базасида топилди: <b>{len(matched_splitters)} та</b>\n")
        for s in matched_splitters[:5]:
            lines.append(
                f"📍 <b>{html.quote(s['town'])}</b> — <b>{html.quote(s['number'])}</b> ({html.quote(s['splitter'])} / {html.quote(s['model'])})\n"
                f"   🏠 Манзил: {html.quote(s['address'])} | S/N: <code>{html.quote(s['real_sn'])}</code>"
            )

    if not matched_ports and not extra_zone_rows and not matched_splitters:
        lines.append("ℹ️ Базада ҳозирча бу OLT бўйича ёзув топилмади (тугма фаол).")

    text_out = "\n".join(lines)
    return text_out[:4000] if len(text_out) > 4000 else text_out


def search_all_databases(query: str) -> str:
    q = query.lower().strip()
    if len(q) < 2:
        return "⚠️ Қидирув учун камида 2 та белги киритинг."

    all_ports = markaz_olt_list + tayanch_olt_list + toma_olt_list + markaz2_olt_list + paxtakor_olt_list
    olt_hits = [
        p for p in all_ports
        if q in f"{p['splitter']} {p['client']} {p['login']} {p['phone']} {p['ip_phone']} {p['ip']} {p['address']} {p.get('ls', '')}".lower()
    ]

    sub_hits = [
        s for s in subscribers_list
        if q in f"{s['client']} {s['login']} {s['phone']} {s['msisdn']} {s['address']}".lower()
    ]

    sp_hits = [
        sp for sp in splitters_list
        if q in f"{sp['number']} {sp['splitter']} {sp['model']} {sp['address']} {sp['town']} {sp['real_sn']}".lower()
    ]

    toma_sp_hits = [
        e for e in toma_equipment_list
        if q in f"{e['set']} {e['number']} {e['address']} {e['serial']}".lower()
    ]

    xonkobod_hits = [
        e for e in xonkobod_equipment_list
        if q in f"{e['set']} {e['number']} {e['address']} {e['serial']}".lower()
    ]

    yosh_kuch_hits = [
        e for e in yosh_kuch_equipment_list
        if q in f"{e['set']} {e['number']} {e['street']} {e['address']}".lower()
    ]

    navoi_hits = [
        e for e in navoi_equipment_list
        if q in f"{e['set']} {e['number']} {e['repeat_code']} {e['address']}".lower()
    ]

    markaz2_hits = [
        e for e in markaz2_scheme_list
        if q in f"{e['set']} {e['splitter_single']} {e['orks_os']} {e['splitter_ur']} {e['port_1xn']} {e['address']}".lower()
    ]

    durvadik_hits = [
        e for e in durvadik_list
        if q in f"{e['set']} {e['number']} {e['address']}".lower()
    ]

    paxtakor_hits = [
        e for e in paxtakor_list
        if q in f"{e['set']} {e['number']} {e['address']}".lower()
    ]

    has_any = any([
        olt_hits, sub_hits, sp_hits, toma_sp_hits, xonkobod_hits,
        yosh_kuch_hits, navoi_hits, markaz2_hits, durvadik_hits, paxtakor_hits
    ])
    if not has_any:
        return f"❌ <b>«{html.quote(query)}»</b> бўйича ҳеч нарса топилмади."

    out = [f"🔎 <b>Қидирув натижалари («{html.quote(query)}»):</b>"]

    if olt_hits:
        out.append(f"\n🔌 <b>OLT портларида ({len(olt_hits)} та):</b>")
        for p in olt_hits[:8]:
            extra = []
            if p.get("ls") and p["ls"] != "-":
                extra.append(f"Л/С: <code>{html.quote(p['ls'])}</code>")
            if p["ip_phone"] != "-":
                extra.append(f"IP-тел: {html.quote(p['ip_phone'])}")
            if p["ip"] != "-":
                extra.append(f"IP: <code>{html.quote(p['ip'])}</code>")
            extra_str = f" | {' | '.join(extra)}" if extra else ""
            out.append(
                f"• <b>{html.quote(p['splitter'])}</b> ({html.quote(p['port'])}-порт) — <b>{html.quote(p['client'])}</b>\n"
                f"  🔑 <code>{html.quote(p['login'])}</code> | 📞 {html.quote(p['phone'])}{extra_str}\n"
                f"  🏠 {html.quote(p['address'])}"
            )

    if sub_hits:
        out.append(f"\n👥 <b>Абонентлар базасида ({len(sub_hits)} та):</b>")
        for s in sub_hits[:5]:
            out.append(
                f"• <b>{html.quote(s['client'])}</b> (<code>{html.quote(s['login'])}</code>)\n"
                f"  📞 {html.quote(s['phone'])} | Тариф: {html.quote(s['rate_plan'])} | Баланс: {html.quote(s['balance'])}\n"
                f"  🏠 {html.quote(s['address'])}"
            )

    if sp_hits:
        out.append(f"\n⚡ <b>Сплиттерлар базасида ({len(sp_hits)} та):</b>")
        for sp in sp_hits[:5]:
            out.append(
                f"• <b>{html.quote(sp['number'])}</b> ({html.quote(sp['splitter'])} / {html.quote(sp['model'])})\n"
                f"  📍 {html.quote(sp['town'])}, {html.quote(sp['address'])} | S/N: <code>{html.quote(sp['real_sn'])}</code>"
            )

    if toma_sp_hits:
        out.append(f"\n📡 <b>TOMA сплиттерларида ({len(toma_sp_hits)} та):</b>")
        for e in toma_sp_hits[:6]:
            out.append(
                f"• <b>{html.quote(e['number'])}</b> ({html.quote(e['set'])})\n"
                f"  🔢 S/N: <code>{html.quote(e['serial'])}</code> | 🏠 {html.quote(e['address'])}"
            )

    if xonkobod_hits:
        out.append(f"\n🏘 <b>OLT Xonkobod сплиттерларида ({len(xonkobod_hits)} та):</b>")
        for e in xonkobod_hits[:5]:
            out.append(
                f"• <b>{html.quote(e['number'])}</b> ({html.quote(e['set'])})\n"
                f"  🔢 S/N: <code>{html.quote(e['serial'])}</code> | 🏠 {html.quote(e['address'])}"
            )

    if yosh_kuch_hits:
        out.append(f"\n🌱 <b>OLT Yosh kuch сплиттерларида ({len(yosh_kuch_hits)} та):</b>")
        for e in yosh_kuch_hits[:5]:
            out.append(
                f"• <b>{html.quote(e['number'])}</b> ({html.quote(e['set'])})\n"
                f"  🛣 Кўча: {html.quote(e['street'])} | 🏠 {html.quote(e['address'])}"
            )

    if navoi_hits:
        out.append(f"\n🧭 <b>OLT Navoi сплиттерларида ({len(navoi_hits)} та):</b>")
        for e in navoi_hits[:5]:
            out.append(
                f"• <b>{html.quote(e['number'])}</b> ({html.quote(e['set'])})\n"
                f"  🏠 {html.quote(e['address'])}"
            )

    if markaz2_hits:
        out.append(f"\n🏙 <b>OLT Markaz 2 схемасида ({len(markaz2_hits)} та):</b>")
        for e in markaz2_hits[:5]:
            out.append(
                f"• <b>{html.quote(e['splitter_single'])}</b> / <b>{html.quote(e['splitter_ur'])}</b> ({html.quote(e['port_1xn'])})\n"
                f"  🏠 {html.quote(e['address'])}"
            )

    if durvadik_hits:
        out.append(f"\n📍 <b>OLT Durvadik сплиттерларида ({len(durvadik_hits)} та):</b>")
        for e in durvadik_hits[:5]:
            out.append(
                f"• <b>{html.quote(e['number'])}</b> ({html.quote(e['set'])})\n"
                f"  🏠 {html.quote(e['address'])}"
            )

    if paxtakor_hits:
        out.append(f"\n🌾 <b>OLT Paxtakor сплиттерларида ({len(paxtakor_hits)} та):</b>")
        for e in paxtakor_hits[:5]:
            out.append(
                f"• <b>{html.quote(e['number'])}</b> ({html.quote(e['set'])})\n"
                f"  🏠 {html.quote(e['address'])}"
            )

    text_res = "\n".join(out)
    return text_res[:4000] if len(text_res) > 4000 else text_res


@dp.message(CommandStart())
async def command_start_handler(message: Message) -> None:
    if message.from_user.id == ADMIN_ID or message.from_user.id in authorized_users:
        user_name = html.quote(message.from_user.first_name)
        await message.answer(
            f"Ассалому алайкум, {user_name}!\n"
            f"<b>@STP_Xonqa_bot</b> хизматингизга тайёр. Керакли бўлимни танланг:",
            reply_markup=keyboard
        )
    else:
        await message.answer("🔐 Ассалому алайкум! Ботдан фойдаланиш учун махфий паролни киритинг:")


@dp.message(Command("stats"))
async def stats_handler(message: Message) -> None:
    if message.from_user.id != ADMIN_ID:
        return
    mkz_busy = sum(1 for x in markaz_olt_list if x["client"] != "Бўш порт")
    t_busy = sum(1 for x in tayanch_olt_list if x["client"] != "Бўш порт")
    m_busy = sum(1 for x in toma_olt_list if x["client"] != "Бўш порт")
    await message.answer(
        f"📊 Паролни киритиб уланган ходимлар: {len(authorized_users)} та\n"
        f"📦 Сплиттерлар: {len(splitters_list)} та\n"
        f"🏢 Markaz OLT: {len(markaz_splitters_order)} та сплиттер, {len(markaz_olt_list)} та порт (Банд: {mkz_busy} та)\n"
        f"🔌 Tayanch OLT: {len(tayanch_splitters_order)} та сплиттер, {len(tayanch_olt_list)} та порт (Банд: {t_busy} та)\n"
        f"👷 Tayanch OLT монтёри: <b>{html.quote(tayanch_montyor)}</b>\n"
        f"📡 TOMA OLT: {len(toma_splitters_order)} та сплиттер, {len(toma_olt_list)} та порт (Банд: {m_busy} та), ускуналар: {len(toma_equipment_list)} та\n"
        f"🏘 Xonkobod: {len(xonkobod_equipment_list)} та | 🌱 Yosh kuch: {len(yosh_kuch_equipment_list)} та | 🧭 Navoi: {len(navoi_equipment_list)} та\n"
        f"🏙 Markaz 2 схема: {len(markaz2_scheme_list)} та, портлар: {len(markaz2_olt_list)} та\n"
        f"📍 Durvadik: {len(durvadik_list)} та | 🌾 Paxtakor: {len(paxtakor_list)} та (портлар: {len(paxtakor_olt_list)} та)\n"
        f"🏢 Қўшимча OLT тугмалари: {len(EXTRA_OLT_NAMES)} та\n"
        f"👥 Хонқа абонентлари: {len(subscribers_list)} та"
    )


@dp.message()
async def text_handler(message: Message) -> None:
    if not message.text:
        return
    user_id = message.from_user.id
    text = message.text.strip()

    if user_id != ADMIN_ID and user_id not in authorized_users:
        if text == SECRET_PASSWORD:
            authorized_users.add(user_id)
            user_name = html.quote(message.from_user.first_name)
            await message.answer(
                f"✅ Пароль тўғри! Хуш келибсиз, {user_name}.\nКеракли бўлимни танланг:",
                reply_markup=keyboard
            )
        else:
            await message.answer("❌ Пароль нотўғри! Қайта уриниб кўринг:")
        return

    if text == "🌐 Интернет тарифлари":
        await message.answer(
            "<b>UZTELECOM Home Интернет тарифлари (Ҳаммаси бирга):</b>\n\n"
            "🔥 <b>Ҳаммаси бирга 4</b> (500 Мбит/с) - 500 000 сўм/ой\n"
            "🔥 <b>Ҳаммаси бирга 3+</b> (350 Мбит/с) - 350 000 сўм/ой\n"
            "🔥 <b>Ҳаммаси бирга 3</b> (250 Мбит/с) - 215 000 сўм/ой\n"
            "🔥 <b>Ҳаммаси бирга 2+</b> (150 Мбит/с) - 175 000 сўм/ой\n\n"
            "📞 Масъул: +998995603937"
        )
    elif text == "🔍 Абонент ва сплиттер қидириш":
        await message.answer(
            "🔍 Қидирмоқчи бўлган абонент логини, Ф.И.Ш., телефон рақами, манзил, S/N, IP ёки сплиттер номини киритинг "
            "(масалан: <code>m1382825</code>, <code>1/1/1</code>, <code>14/16/4</code> ёки <code>Деҳқонбозор</code>):"
        )
    elif text == "🏢 Markaz OLT":
        if not markaz_splitters_order:
            await message.answer("❌ Markaz OLT базаси бўш ёки файл топилмади.")
            return
        mkz_busy = sum(1 for x in markaz_olt_list if x["client"] != "Бўш порт")
        await message.answer(
            f"🏢 <b>Markaz OLT сплиттерлари</b>\n"
            f"👷 Участка монтёри: <b>{html.quote(markaz_montyor)}</b>\n"
            f"📊 Жами: {len(markaz_splitters_order)} та сплиттер, {mkz_busy}/{len(markaz_olt_list)} порт банд\n"
            f"Керакли сплиттерни танланг:",
            reply_markup=build_olt_page_keyboard(
                markaz_splitters_order, markaz_by_splitter, ["OLT Markaz"], "m1olt", 0
            )
        )
    elif text == "🔌 Tayanch OLT":
        if not tayanch_splitters_order:
            await message.answer("❌ Tayanch OLT базаси бўш ёки файл топилмади.")
            return
        t_busy = sum(1 for x in tayanch_olt_list if x["client"] != "Бўш порт")
        await message.answer(
            f"🔌 <b>Tayanch OLT сплиттерлари</b>\n"
            f"👷 Участка монтёри: <b>{html.quote(tayanch_montyor)}</b>\n"
            f"📊 Жами: {len(tayanch_splitters_order)} та сплиттер, {t_busy}/{len(tayanch_olt_list)} порт банд\n"
            f"Керакли сплиттерни танланг:",
            reply_markup=build_olt_page_keyboard(
                tayanch_splitters_order, tayanch_by_splitter, ["OLT Таянч"], "tolt", 0
            )
        )
    elif text == "📡 TOMA":
        if not toma_splitters_order:
            await message.answer("❌ TOMA OLT базаси бўш ёки файл топилмади.")
            return
        m_busy = sum(1 for x in toma_olt_list if x["client"] != "Бўш порт")
        await message.answer(
            f"📡 <b>TOMA OLT сплиттерлари</b>\n"
            f"👷 Участка монтёри: <b>{html.quote(toma_montyor)}</b>\n"
            f"📊 Жами: {len(toma_splitters_order)} та сплиттер, {m_busy}/{len(toma_olt_list)} порт банд\n"
            f"Керакли сплиттерни танланг:",
            reply_markup=build_olt_page_keyboard(
                toma_splitters_order, toma_by_splitter, ["OLT ТOMA", "OLT TOMA", "OLT ТОМА"], "molt", 0
            )
        )
    elif text == "👷 Электрамонтёрлар":
        await message.answer(
            "👷 <b>Хонқа тумани электрамонтёрлари рўйхати:</b>\nМаълумот олиш учун ходимни танланг:",
            reply_markup=build_electricians_keyboard()
        )
    elif text in EXTRA_OLT_BUTTON_MAP:
        olt_name = EXTRA_OLT_BUTTON_MAP[text]
        await message.answer(format_extra_olt_summary(olt_name))
    else:
        await message.answer(search_all_databases(text))


# ==================== CALLBACK HANDLERS ====================

@dp.callback_query(F.data.startswith("m1olt_"))
async def markaz_olt_callback(call: CallbackQuery) -> None:
    parts = call.data.split("_")
    action = parts[1]

    if action == "noop":
        await call.answer()
        return

    if action == "pg":
        page = int(parts[2])
        mkz_busy = sum(1 for x in markaz_olt_list if x["client"] != "Бўш порт")
        await call.message.edit_text(
            f"🏢 <b>Markaz OLT сплиттерлари</b>\n"
            f"👷 Участка монтёри: <b>{html.quote(markaz_montyor)}</b>\n"
            f"📊 Жами: {len(markaz_splitters_order)} та сплиттер, {mkz_busy}/{len(markaz_olt_list)} порт банд\n"
            f"Керакли сплиттерни танланг:",
            reply_markup=build_olt_page_keyboard(
                markaz_splitters_order, markaz_by_splitter, ["OLT Markaz"], "m1olt", page
            )
        )
        await call.answer()

    elif action == "sp":
        idx = int(parts[2])
        page = int(parts[3])
        if 0 <= idx < len(markaz_splitters_order):
            sp_name = markaz_splitters_order[idx]
            text = format_splitter_ports_text(sp_name, markaz_by_splitter, markaz_montyor)
            back_kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="⬅️ Сплиттерлар рўйхатига қайтиш", callback_data=f"m1olt_pg_{page}")]
            ])
            await call.message.edit_text(text[:4090], reply_markup=back_kb)
        await call.answer()


@dp.callback_query(F.data.startswith("tolt_"))
async def tayanch_olt_callback(call: CallbackQuery) -> None:
    parts = call.data.split("_")
    action = parts[1]

    if action == "noop":
        await call.answer()
        return

    if action == "pg":
        page = int(parts[2])
        t_busy = sum(1 for x in tayanch_olt_list if x["client"] != "Бўш порт")
        await call.message.edit_text(
            f"🔌 <b>Tayanch OLT сплиттерлари</b>\n"
            f"👷 Участка монтёри: <b>{html.quote(tayanch_montyor)}</b>\n"
            f"📊 Жами: {len(tayanch_splitters_order)} та сплиттер, {t_busy}/{len(tayanch_olt_list)} порт банд\n"
            f"Керакли сплиттерни танланг:",
            reply_markup=build_olt_page_keyboard(
                tayanch_splitters_order, tayanch_by_splitter, ["OLT Таянч"], "tolt", page
            )
        )
        await call.answer()

    elif action == "sp":
        idx = int(parts[2])
        page = int(parts[3])
        if 0 <= idx < len(tayanch_splitters_order):
            sp_name = tayanch_splitters_order[idx]
            text = format_splitter_ports_text(sp_name, tayanch_by_splitter, tayanch_montyor)
            back_kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="⬅️ Сплиттерлар рўйхатига қайтиш", callback_data=f"tolt_pg_{page}")]
            ])
            await call.message.edit_text(text[:4090], reply_markup=back_kb)
        await call.answer()


@dp.callback_query(F.data.startswith("molt_"))
async def toma_olt_callback(call: CallbackQuery) -> None:
    parts = call.data.split("_")
    action = parts[1]

    if action == "noop":
        await call.answer()
        return

    if action == "pg":
        page = int(parts[2])
        m_busy = sum(1 for x in toma_olt_list if x["client"] != "Бўш порт")
        await call.message.edit_text(
            f"📡 <b>TOMA OLT сплиттерлари</b>\n"
            f"👷 Участка монтёри: <b>{html.quote(toma_montyor)}</b>\n"
            f"📊 Жами: {len(toma_splitters_order)} та сплиттер, {m_busy}/{len(toma_olt_list)} порт банд\n"
            f"Керакли сплиттерни танланг:",
            reply_markup=build_olt_page_keyboard(
                toma_splitters_order, toma_by_splitter, ["OLT ТOMA", "OLT TOMA", "OLT ТОМА"], "molt", page
            )
        )
        await call.answer()

    elif action == "sp":
        idx = int(parts[2])
        page = int(parts[3])
        if 0 <= idx < len(toma_splitters_order):
            sp_name = toma_splitters_order[idx]
            text = format_splitter_ports_text(sp_name, toma_by_splitter, toma_montyor)
            back_kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="⬅️ Сплиттерлар рўйхатига қайтиш", callback_data=f"molt_pg_{page}")]
            ])
            await call.message.edit_text(text[:4090], reply_markup=back_kb)
        await call.answer()


@dp.callback_query(F.data.startswith("elect_"))
async def electrician_callback(call: CallbackQuery) -> None:
    if call.data == "elect_back":
        await call.message.edit_text(
            "👷 <b>Хонқа тумани электрамонтёрлари рўйхати:</b>\nМаълумот олиш учун ходимни танланг:",
            reply_markup=build_electricians_keyboard()
        )
        await call.answer()
        return

    info = ELECTRICIANS_DATA.get(call.data)
    if info:
        text = (
            f"👷 <b>{html.quote(info['name'])}</b>\n\n"
            f"📞 Телефон: <code>{html.quote(info['phone'])}</code>\n"
            f"📍 Ҳудуд: {html.quote(info['zone'])}\n"
            f"🛠 Вазифаси: {html.quote(info['task'])}"
        )
        back_kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⬅️ Рўйхатга қайтиш", callback_data="elect_back")]
        ])
        await call.message.edit_text(text, reply_markup=back_kb)
    await call.answer()


# ==================== HEALTHCHECK & MAIN ====================

async def healthcheck(request):
    return web.Response(text="Bot is running!")


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", healthcheck)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


async def main() -> None:
    await start_web_server()
    bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
