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
