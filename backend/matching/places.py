"""Danh mục tỉnh/thành và bảng ánh xạ tên cũ -> tỉnh hiện hành.

Mã tỉnh dùng 34 đơn vị cấp tỉnh sau sắp xếp năm 2025. Tên cũ (63 tỉnh trước
2025 và các tỉnh hợp nhất thời kỳ 1976-1997) ánh xạ sang một hoặc nhiều mã mới,
vì thân nhân thường ghi quê quán theo tên thời liệt sĩ nhập ngũ.

Lưu ý: chỉ chuẩn hóa ở cấp tỉnh; cấp huyện/xã so khớp mờ theo tên.
"""

# mã -> tên hiển thị hiện hành
PROVINCES = {
    "ha-noi": "Hà Nội",
    "hue": "Huế",
    "lai-chau": "Lai Châu",
    "dien-bien": "Điện Biên",
    "son-la": "Sơn La",
    "lang-son": "Lạng Sơn",
    "quang-ninh": "Quảng Ninh",
    "thanh-hoa": "Thanh Hóa",
    "nghe-an": "Nghệ An",
    "ha-tinh": "Hà Tĩnh",
    "cao-bang": "Cao Bằng",
    "tuyen-quang": "Tuyên Quang",
    "lao-cai": "Lào Cai",
    "thai-nguyen": "Thái Nguyên",
    "phu-tho": "Phú Thọ",
    "bac-ninh": "Bắc Ninh",
    "hung-yen": "Hưng Yên",
    "hai-phong": "Hải Phòng",
    "ninh-binh": "Ninh Bình",
    "quang-tri": "Quảng Trị",
    "da-nang": "Đà Nẵng",
    "quang-ngai": "Quảng Ngãi",
    "gia-lai": "Gia Lai",
    "khanh-hoa": "Khánh Hòa",
    "lam-dong": "Lâm Đồng",
    "dak-lak": "Đắk Lắk",
    "ho-chi-minh": "TP. Hồ Chí Minh",
    "dong-nai": "Đồng Nai",
    "tay-ninh": "Tây Ninh",
    "can-tho": "Cần Thơ",
    "vinh-long": "Vĩnh Long",
    "dong-thap": "Đồng Tháp",
    "ca-mau": "Cà Mau",
    "an-giang": "An Giang",
}

# tên cũ/tên gọi khác (đã bỏ dấu, chữ thường) -> mã tỉnh hiện hành
_OLD = {
    # 63 tỉnh trước 2025
    "ha noi": "ha-noi", "ha tay": "ha-noi", "thua thien hue": "hue", "hue": "hue",
    "lai chau": "lai-chau", "dien bien": "dien-bien", "son la": "son-la",
    "lang son": "lang-son", "quang ninh": "quang-ninh", "thanh hoa": "thanh-hoa",
    "nghe an": "nghe-an", "ha tinh": "ha-tinh", "cao bang": "cao-bang",
    "tuyen quang": "tuyen-quang", "ha giang": "tuyen-quang",
    "lao cai": "lao-cai", "yen bai": "lao-cai",
    "thai nguyen": "thai-nguyen", "bac kan": "thai-nguyen", "bac can": "thai-nguyen",
    "phu tho": "phu-tho", "vinh phuc": "phu-tho", "hoa binh": "phu-tho",
    "bac ninh": "bac-ninh", "bac giang": "bac-ninh",
    "hung yen": "hung-yen", "thai binh": "hung-yen",
    "hai phong": "hai-phong", "hai duong": "hai-phong",
    "ninh binh": "ninh-binh", "ha nam": "ninh-binh", "nam dinh": "ninh-binh",
    "quang tri": "quang-tri", "quang binh": "quang-tri",
    "da nang": "da-nang", "quang nam": "da-nang",
    "quang ngai": "quang-ngai", "kon tum": "quang-ngai", "kontum": "quang-ngai",
    "gia lai": "gia-lai", "binh dinh": "gia-lai",
    "khanh hoa": "khanh-hoa", "ninh thuan": "khanh-hoa",
    "lam dong": "lam-dong", "dak nong": "lam-dong", "dac nong": "lam-dong", "binh thuan": "lam-dong",
    "dak lak": "dak-lak", "dac lac": "dak-lak", "daklak": "dak-lak", "phu yen": "dak-lak",
    "ho chi minh": "ho-chi-minh", "hcm": "ho-chi-minh", "sai gon": "ho-chi-minh",
    # KHÔNG dùng "gia định": trùng với "gia đình" (người thân) có trong gần như mọi bài
    "binh duong": "ho-chi-minh",
    "ba ria vung tau": "ho-chi-minh", "ba ria": "ho-chi-minh", "vung tau": "ho-chi-minh",
    "dong nai": "dong-nai", "binh phuoc": "dong-nai",
    "tay ninh": "tay-ninh", "long an": "tay-ninh",
    "can tho": "can-tho", "soc trang": "can-tho", "hau giang": "can-tho",
    "vinh long": "vinh-long", "ben tre": "vinh-long", "tra vinh": "vinh-long",
    "dong thap": "dong-thap", "tien giang": "dong-thap",
    "ca mau": "ca-mau", "bac lieu": "ca-mau",
    "an giang": "an-giang", "kien giang": "an-giang",
}

# Tỉnh hợp nhất thời kỳ 1976-1997 -> nhiều tỉnh hiện hành
_HISTORIC = {
    "ha nam ninh": {"ninh-binh"},
    "nghe tinh": {"nghe-an", "ha-tinh"},
    "binh tri thien": {"quang-tri", "hue"},
    "ha son binh": {"ha-noi", "phu-tho"},
    "vinh phu": {"phu-tho"},
    "hai hung": {"hai-phong", "hung-yen"},
    "ha bac": {"bac-ninh"},
    "bac thai": {"thai-nguyen"},
    "hoang lien son": {"lao-cai"},
    "ha tuyen": {"tuyen-quang"},
    "cao lang": {"cao-bang", "lang-son"},
    "quang nam da nang": {"da-nang"},
    "nghia binh": {"quang-ngai", "gia-lai"},
    "phu khanh": {"dak-lak", "khanh-hoa"},
    "thuan hai": {"khanh-hoa", "lam-dong"},
    "gia lai kon tum": {"gia-lai", "quang-ngai"},
    "song be": {"ho-chi-minh", "dong-nai"},
    "cuu long": {"vinh-long"},
    "minh hai": {"ca-mau"},
    "hau giang cu": {"can-tho"},
}

PROVINCE_ALIASES: dict[str, set[str]] = {k: {v} for k, v in _OLD.items()}
PROVINCE_ALIASES.update(_HISTORIC)

# --- Tỉnh "cũ" (trước 2025) để so khớp chính xác hơn ------------------------
# Dữ liệu liệt sĩ ghi quê theo tên tỉnh thời đó. Hai bản ghi cùng tỉnh MỚI nhưng khác tỉnh CŨ
# (VD: Thái Bình và Hưng Yên, nay cùng là Hưng Yên) thường là hai nơi khác nhau.
# Giá trị: tập tên tỉnh cũ chuẩn (63 tỉnh) mà tên gọi có thể chỉ tới.
_SYNONYM = {
    "thua thien hue": "hue", "bac can": "bac kan", "kontum": "kon tum", "dac nong": "dak nong",
    "dac lac": "dak lak", "daklak": "dak lak", "hcm": "ho chi minh", "sai gon": "ho chi minh",
    "ba ria": "ba ria vung tau", "vung tau": "ba ria vung tau",
}
_HISTORIC_MEMBERS = {
    "ha nam ninh": {"ha nam", "nam dinh", "ninh binh"},
    "nghe tinh": {"nghe an", "ha tinh"},
    "binh tri thien": {"quang binh", "quang tri", "hue"},
    "ha son binh": {"ha tay", "hoa binh"},
    "vinh phu": {"vinh phuc", "phu tho"},
    "hai hung": {"hai duong", "hung yen"},
    "ha bac": {"bac ninh", "bac giang"},
    "bac thai": {"bac kan", "thai nguyen"},
    "hoang lien son": {"lao cai", "yen bai"},
    "ha tuyen": {"ha giang", "tuyen quang"},
    "cao lang": {"cao bang", "lang son"},
    "quang nam da nang": {"quang nam", "da nang"},
    "nghia binh": {"quang ngai", "binh dinh"},
    "phu khanh": {"phu yen", "khanh hoa"},
    "thuan hai": {"ninh thuan", "binh thuan"},
    "gia lai kon tum": {"gia lai", "kon tum"},
    "song be": {"binh duong", "binh phuoc"},
    "cuu long": {"vinh long", "tra vinh"},
    "minh hai": {"ca mau", "bac lieu"},
    "hau giang cu": {"can tho", "soc trang", "hau giang"},
}
OLD_PROVINCE_OF: dict[str, set[str]] = {}
for _alias in PROVINCE_ALIASES:
    if _alias in _HISTORIC_MEMBERS:
        OLD_PROVINCE_OF[_alias] = _HISTORIC_MEMBERS[_alias]
    else:
        OLD_PROVINCE_OF[_alias] = {_SYNONYM.get(_alias, _alias)}
# Hà Tây nay thuộc Hà Nội: coi là cùng tỉnh cũ với Hà Nội để không phạt sai
OLD_PROVINCE_OF["ha tay"] = {"ha tay", "ha noi"}


def province_name(code: str) -> str:
    return PROVINCES.get(code, code)


# --- Khoảng cách giữa các tỉnh (luật M29) -------------------------------------
# Tọa độ gần đúng (vĩ độ, kinh độ) tỉnh lỵ của 63 tỉnh cũ: đủ để biết hai nơi gần hay xa nhau (sai số vài chục km).
OLD_PROVINCE_COORDS: dict[str, tuple[float, float]] = {
    "ha noi": (21.03, 105.85), "ha tay": (20.97, 105.78), "hai phong": (20.86, 106.68), "hai duong": (20.94, 106.33),
    "hung yen": (20.65, 106.05), "thai binh": (20.45, 106.34), "nam dinh": (20.42, 106.17), "ha nam": (20.54, 105.91),
    "ninh binh": (20.25, 105.97), "vinh phuc": (21.31, 105.60), "phu tho": (21.32, 105.40), "bac ninh": (21.18, 106.07),
    "bac giang": (21.27, 106.19), "quang ninh": (20.95, 107.08), "thai nguyen": (21.59, 105.85),
    "bac kan": (22.15, 105.83), "cao bang": (22.67, 106.26), "lang son": (21.85, 106.76), "ha giang": (22.82, 104.98),
    "tuyen quang": (21.82, 105.21), "yen bai": (21.72, 104.90), "lao cai": (22.48, 103.97), "lai chau": (22.40, 103.46),
    "dien bien": (21.39, 103.02), "son la": (21.33, 103.91), "hoa binh": (20.81, 105.34), "thanh hoa": (19.81, 105.78),
    "nghe an": (18.67, 105.68), "ha tinh": (18.34, 105.91), "quang binh": (17.47, 106.60), "quang tri": (16.75, 107.19),
    "hue": (16.46, 107.59), "da nang": (16.05, 108.20), "quang nam": (15.57, 108.47), "quang ngai": (15.12, 108.80),
    "binh dinh": (13.78, 109.22), "phu yen": (13.09, 109.30), "khanh hoa": (12.24, 109.19), "ninh thuan": (11.56, 108.99),
    "binh thuan": (10.93, 108.10), "kon tum": (14.35, 108.00), "gia lai": (13.98, 108.00), "dak lak": (12.67, 108.04),
    "dak nong": (12.00, 107.69), "lam dong": (11.94, 108.44), "binh phuoc": (11.53, 106.88), "binh duong": (10.98, 106.65),
    "dong nai": (10.95, 106.82), "tay ninh": (11.31, 106.10), "ba ria vung tau": (10.50, 107.17),
    "ho chi minh": (10.78, 106.70), "long an": (10.54, 106.41), "tien giang": (10.36, 106.36), "ben tre": (10.24, 106.38),
    "tra vinh": (9.93, 106.35), "vinh long": (10.25, 105.97), "dong thap": (10.46, 105.64), "an giang": (10.39, 105.44),
    "kien giang": (10.01, 105.08), "can tho": (10.03, 105.78), "hau giang": (9.78, 105.47), "soc trang": (9.60, 105.97),
    "bac lieu": (9.29, 105.72), "ca mau": (9.18, 105.15),
}

# Nghĩa trang nổi tiếng mà tên không có tên tỉnh -> tỉnh cũ
CEMETERY_PROVINCE_HINTS = {
    "truong son": {"quang tri"}, "duong 9": {"quang tri"}, "thanh co": {"quang tri"},
    "hang duong": {"ba ria vung tau"}, "con dao": {"ba ria vung tau"}, "vi xuyen": {"ha giang"},
    "a luoi": {"hue"}, "ngoc hoi": {"kon tum"}, "dak to": {"kon tum"}, "tan bien": {"tay ninh"},
}

# Vùng hoạt động của quân khu / tỉnh đội (đơn vị gắn với địa bàn). Sư đoàn chủ lực đánh nhiều chiến trường nên không dùng.
MILITARY_REGION_PROVINCES = {
    "qk1": {"thai nguyen", "bac kan", "cao bang", "lang son", "bac giang", "bac ninh"},
    "qk2": {"phu tho", "vinh phuc", "yen bai", "lao cai", "tuyen quang", "ha giang", "lai chau", "dien bien", "son la",
            "hoa binh"},
    "qk3": {"hai phong", "quang ninh", "hai duong", "hung yen", "thai binh", "nam dinh", "ha nam", "ninh binh"},
    "qk4": {"thanh hoa", "nghe an", "ha tinh", "quang binh", "quang tri", "hue"},
    "qk5": {"da nang", "quang nam", "quang ngai", "binh dinh", "phu yen", "khanh hoa", "kon tum", "gia lai", "dak lak",
            "dak nong", "ninh thuan"},
    "qk7": {"ho chi minh", "binh duong", "binh phuoc", "tay ninh", "dong nai", "ba ria vung tau", "long an",
            "lam dong", "binh thuan"},
    "qk9": {"can tho", "hau giang", "soc trang", "bac lieu", "ca mau", "an giang", "kien giang", "dong thap",
            "tien giang", "ben tre", "tra vinh", "vinh long"},
}


def distance_km(a: str, b: str) -> float | None:
    """Khoảng cách đường chim bay (km) giữa tỉnh lỵ hai tỉnh cũ; None nếu không biết tọa độ."""
    import math
    pa, pb = OLD_PROVINCE_COORDS.get(a), OLD_PROVINCE_COORDS.get(b)
    if not pa or not pb:
        return None
    la1, lo1, la2, lo2 = map(math.radians, (*pa, *pb))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))
