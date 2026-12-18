"""Danh mục các luật hệ thống áp dụng, kèm NGUYÊN NHÂN và CĂN CỨ cụ thể.

Mỗi luật có:
- ``title``  : tên ngắn
- ``effect`` : luật làm gì (con số cụ thể trong code)
- ``reason`` : vì sao cần luật này
- ``basis``  : căn cứ (văn bản pháp luật, mốc lịch sử hành chính, thống kê từ dữ liệu thật, đặc điểm nghiệp vụ)
- ``kind``   : "phap_ly" | "lich_su" | "du_lieu" | "nghiep_vu"
- ``where``  : vị trí trong code

Khi chấm một cặp, ``scoring.score`` ghi lại mã các luật đã kích hoạt (``breakdown["rules"]``);
``explain`` đổi mã thành lời giải thích để người kiểm duyệt thấy VÌ SAO điểm là như vậy.

Số liệu "du_lieu" đo trên CSDL thật ngày 26/11/2026 (600.459 bản ghi nguồn).
Số hiệu văn bản pháp luật cần đối chiếu lại bản gốc trước khi đưa vào báo cáo chính thức.
"""

KIND_LABELS = {
    "phap_ly": "Văn bản pháp luật",
    "lich_su": "Mốc lịch sử hành chính",
    "du_lieu": "Thống kê từ dữ liệu thật",
    "nghiep_vu": "Đặc điểm nghiệp vụ / tiếng Việt",
}

# Các tỉnh hợp nhất sau năm 1976 và thời điểm tách lại (để giải thích luật tỉnh cũ)
HISTORIC_PROVINCES = {
    "ha nam ninh": ("Hà Nam Ninh", "1976–1991", "Hà Nam + Nam Định + Ninh Bình"),
    "nghe tinh": ("Nghệ Tĩnh", "1976–1991", "Nghệ An + Hà Tĩnh"),
    "binh tri thien": ("Bình Trị Thiên", "1976–1989", "Quảng Bình + Quảng Trị + Thừa Thiên"),
    "ha son binh": ("Hà Sơn Bình", "1976–1991", "Hà Tây + Hòa Bình"),
    "vinh phu": ("Vĩnh Phú", "1968–1996", "Vĩnh Phúc + Phú Thọ"),
    "hai hung": ("Hải Hưng", "1968–1996", "Hải Dương + Hưng Yên"),
    "ha bac": ("Hà Bắc", "1963–1996", "Bắc Ninh + Bắc Giang"),
    "bac thai": ("Bắc Thái", "1965–1996", "Bắc Kạn + Thái Nguyên"),
    "hoang lien son": ("Hoàng Liên Sơn", "1976–1991", "Lào Cai + Yên Bái (+ một phần Nghĩa Lộ)"),
    "ha tuyen": ("Hà Tuyên", "1976–1991", "Hà Giang + Tuyên Quang"),
    "cao lang": ("Cao Lạng", "1976–1978", "Cao Bằng + Lạng Sơn"),
    "quang nam da nang": ("Quảng Nam – Đà Nẵng", "1976–1996", "Quảng Nam + Đà Nẵng"),
    "nghia binh": ("Nghĩa Bình", "1976–1989", "Quảng Ngãi + Bình Định"),
    "phu khanh": ("Phú Khánh", "1976–1989", "Phú Yên + Khánh Hòa"),
    "thuan hai": ("Thuận Hải", "1976–1991", "Ninh Thuận + Bình Thuận"),
    "gia lai kon tum": ("Gia Lai – Kon Tum", "1976–1991", "Gia Lai + Kon Tum"),
    "song be": ("Sông Bé", "1976–1996", "Bình Dương + Bình Phước"),
    "cuu long": ("Cửu Long", "1976–1991", "Vĩnh Long + Trà Vinh"),
    "minh hai": ("Minh Hải", "1976–1996", "Cà Mau + Bạc Liêu"),
    "hau giang cu": ("Hậu Giang (cũ)", "1976–1991", "Cần Thơ + Sóc Trăng"),
}

NQ_202 = ("Nghị quyết 202/2025/QH15 của Quốc hội về sắp xếp đơn vị hành chính cấp tỉnh "
          "(63 → 34 tỉnh, thành; chính quyền mới hoạt động từ 01/07/2025)")
NQ_1975 = ("Nghị quyết của Quốc hội khóa V (20/12/1975) về hợp nhất tỉnh; các tỉnh hợp nhất "
           "tồn tại tới khi tách lại trong giai đoạn 1989–1997")
ND_13 = "Nghị định 13/2023/NĐ-CP về bảo vệ dữ liệu cá nhân (hiệu lực 01/07/2023)"
LUAT_BVDLCN = "Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 (hiệu lực 01/01/2026)"

RULES: dict[str, dict] = {
    # ------------------------------------------------------------------ so khớp: họ tên
    "M01": {
        "title": "Tên chính (chữ cuối) phải trùng",
        "effect": "Nếu chữ cuối của hai họ tên khác nhau (sau khi bỏ dấu) thì độ giống tên tối đa 0,5.",
        "reason": "Tên người Việt rất ngắn; khác một chữ cái là một người khác (An ≠ Anh, Hồ ≠ Thơ). "
                  "Thuật toán so chuỗi thông thường lại cho \"Nguyễn Văn An\" và \"Nguyễn Văn Anh\" giống ~96%.",
        "basis": ["Điều 26 Bộ luật Dân sự 2015: tên của cá nhân gồm họ, chữ đệm (nếu có) và tên — "
                  "chữ cuối là tên gọi định danh",
                  "Dữ liệu: 3.055 bản ghi có tên \"An\" trong 600.459 bản ghi — nếu nới lỏng sẽ kéo theo cả "
                  "\"Anh\", \"Ân\"… thành hàng chục nghìn ứng viên sai"],
        "kind": "nghiep_vu", "where": "matching/scoring.py::_one_name_sim",
    },
    "M02": {
        "title": "Khác họ thì giảm độ giống tên",
        "effect": "Hai bên đều ghi đủ họ tên mà khác họ: độ giống tên tối đa 0,65.",
        "reason": "Cùng tên đệm và tên nhưng khác họ (Nguyễn Văn Dũng / Lý Văn Dũng) là hai người.",
        "basis": ["Điều 26 Bộ luật Dân sự 2015 (họ là thành phần xác định dòng họ)"],
        "kind": "nghiep_vu", "where": "matching/scoring.py::_one_name_sim",
    },
    "M03": {
        "title": "Cùng họ, cùng tên, thiếu tên đệm vẫn coi là gần giống",
        "effect": "Cùng chữ đầu (họ) và chữ cuối (tên): độ giống tên ít nhất 0,85.",
        "reason": "Giấy báo tử, sổ quân thời chiến và bia mộ hay ghi tắt, bỏ tên đệm (Nguyễn An = Nguyễn Văn An).",
        "basis": ["Quan sát trên dữ liệu bia mộ và bài đăng thân nhân"],
        "kind": "nghiep_vu", "where": "matching/scoring.py::_one_name_sim",
    },
    "M04": {
        "title": "Bỏ tiền tố danh xưng trước tên",
        "effect": "Bỏ \"Liệt sĩ\", \"LS\", \"Đ/c\", \"Đồng chí\", \"Ông\", \"Bác\", \"Chú\"… trước khi so tên.",
        "reason": "Cùng một người được ghi \"Liệt sĩ: Nguyễn Huế\" ở nguồn này và \"Nguyễn Huế\" ở nguồn khác.",
        "basis": ["Dữ liệu chinhsachquandoi.gov.vn và danh sách mộ có tiền tố trong cột họ tên"],
        "kind": "du_lieu", "where": "matching/normalize.py::norm_name",
    },
    "M05": {
        "title": "Mộ không rõ tên không tham gia so khớp",
        "effect": "Bản ghi tên \"Lạc danh\", \"Khuyết danh\", \"Vô danh\", \"Chưa rõ tên\"… bị loại khỏi so khớp "
                  "(vẫn tìm được bằng ô tìm kiếm).",
        "reason": "Không có tên thì không thể xác định người; nếu để lại, mọi mộ vô danh sẽ \"trùng tên\" với nhau.",
        "basis": ["Dữ liệu: \"Lạc danh\" 10.009 bản ghi, \"Khuyết danh\" 4.027, \"Mộ LS chưa x.định tên\" 2.962, "
                  "\"Chưa rõ tên\" 2.685, \"Mộ chưa rõ họ tên\" 1.995 — đây là 5 \"tên\" phổ biến nhất trong kho"],
        "kind": "du_lieu", "where": "matching/normalize.py::is_nameless",
    },
    # ------------------------------------------------------------------ so khớp: năm
    "M06": {
        "title": "Năm sinh cho phép lệch tới 5 năm",
        "effect": "Lệch 0 năm = 1,0; 1 = 0,9; 2 = 0,8; 3 = 0,6; 4 = 0,4; 5 = 0,2; hơn 5 năm = 0 và tính là mâu thuẫn. "
                  "Trọng số 10.",
        "reason": "Năm sinh thời chiến kém chính xác nhất trong các trường: nhiều thanh niên khai TĂNG tuổi để đủ tuổi "
                  "nhập ngũ (năm sinh trên hồ sơ sớm hơn thật 1–3 năm), tính tuổi mụ, nhầm âm lịch – dương lịch. "
                  "Thân nhân thường nhớ năm sinh thật, hồ sơ quân đội ghi năm đã khai.",
        "basis": ["Đặc điểm hồ sơ quân nhân thời kỳ kháng chiến chống Mỹ (1955–1975)",
                  "Đánh giá: thêm nhiễu \"khai tăng tuổi 1–3 năm\" vào bộ dữ liệu thử (evaluate_matching)"],
        "kind": "nghiep_vu", "where": "matching/scoring.py::BIRTH_YEAR_SIM",
    },
    "M29": {
        "title": "Chấm theo khoảng cách: nơi hy sinh / địa bàn đơn vị với tỉnh có nghĩa trang",
        "effect": "Trường mới \"place\" (trọng số 8). Lấy tỉnh nơi hy sinh của một bên (nếu không có thì địa bàn đơn "
                  "vị gắn với vùng: quân khu 1–9, tỉnh đội) và so với tỉnh có nghĩa trang hoặc nơi hy sinh của bên "
                  "kia, tính khoảng cách giữa hai tỉnh lỵ: ≤ 60 km = 1,0; ≤ 150 km = 0,85; ≤ 300 km = 0,6; "
                  "≤ 600 km = 0,3; xa hơn = 0,1. Nghĩa trang nằm ngay ở quê quán (hài cốt đã đưa về quê) thì không "
                  "dùng để so. Sư đoàn chủ lực đánh nhiều chiến trường nên không suy ra địa bàn. Không tính là mâu "
                  "thuẫn cứng. Chỉ áp dụng cho cặp có bài đăng (người được tìm ↔ mộ tìm thấy); cặp hai bản ghi nguồn "
                  "(dọn trùng giữa các danh sách mộ) không dùng.",
        "reason": "Liệt sĩ thường được an táng gần nơi hy sinh rồi quy tập về nghĩa trang trong vùng; hy sinh ở "
                  "Quảng Trị mà mộ ở Cà Mau thì ít khả năng là cùng người, trừ khi được đưa về quê. Chỉ là bằng "
                  "chứng phụ vì việc quy tập có thể đưa hài cốt đi xa.",
        "basis": ["Dữ liệu 01/12/2026: 51.147 bản ghi có nơi hy sinh, 622.570 có nghĩa trang, 30.856 có cả hai",
                  "Yêu cầu của chủ dự án (02/12/2026)"],
        "kind": "nghiep_vu", "where": "matching/scoring.py::_place_sim; matching/places.py::OLD_PROVINCE_COORDS",
    },
    "M28": {
        "title": "Tên khác dấu không được chấm 100 điểm",
        "effect": "Hai họ tên giống hệt khi bỏ dấu nhưng khác dấu thì độ giống tên tối đa: khác dấu ở tên chính "
                  "(Tám/Tâm/Tam) 0,8; khác dấu ở họ hoặc tên đệm (Trí/Tri) 0,9; một bên viết không dấu 0,95. "
                  "Đặt dấu kiểu cũ/mới (Thủy/Thuỷ) coi là cùng dấu. Vì vậy cặp khác dấu không bao giờ đạt 100 và "
                  "không được tự gộp (luật M27).",
        "reason": "So khớp chạy trên tên đã bỏ dấu để không lỡ người do gõ sai dấu, nhưng trong tiếng Việt khác dấu "
                  "thường là khác tên. Điểm tuyệt đối chỉ dành cho tên trùng cả dấu.",
        "basis": ["Yêu cầu của chủ dự án (02/12/2026) sau khi thấy cặp \"Nguyễn Trí Thức\" – \"Nguyễn Tri Thức\" "
                  "được 100 điểm và tự gộp"],
        "kind": "nghiep_vu", "where": "matching/scoring.py::_accent_sim",
    },
    "M27": {
        "title": "Tự gộp trùng chắc chắn: 100 điểm, giữa các danh sách mộ / cùng nhóm Facebook / đăng lại y hệt",
        "effect": "Ngay khi chấm xong (và vét lại cuối mỗi lượt quét), cặp có điểm 100 được TỰ GỘP vào chung một hồ "
                  "sơ, không qua hàng duyệt (không xóa gì) "
                  "nếu: hai bản ghi cùng một nguồn; hoặc hai bản ghi KHÁC nguồn (VD file 600.000 mộ và file đính kèm "
                  "bài) cùng họ tên, cùng quê (hoặc cùng nghĩa trang và cùng năm sinh) và cùng ghi một năm hy sinh; "
                  "hoặc hai bài đều nhập từ nhóm Facebook; "
                  "hoặc hai bài cùng người đăng có nội dung y hệt; hai bản ghi cùng thuộc nguồn cộng đồng thì từ 99 "
                  "điểm đã được tự gộp (luật D16). Mọi trường hợp đều phải qua luật D17 (không xung đột nội dung). "
                  "Không tự gộp: mộ không rõ tên, tên một chữ, bản "
                  "ghi khác nguồn thiếu năm hy sinh, cặp bài ↔ bản ghi — các cặp này vẫn chờ người duyệt. Mỗi lần gộp "
                  "ghi nhật ký, tách lại được.",
        "reason": "Điểm 100 nghĩa là mọi trường hai bên cùng có đều khớp. Trong cùng một nguồn, trùng như vậy là do "
                  "nhập lặp (một bia mộ chụp hai ảnh, một bài được đăng lại nhiều lần trong nhóm), không phải hai "
                  "người; bắt người duyệt bấm từng cặp chỉ làm dài hàng chờ. Khác nguồn: các danh sách mộ chép lại "
                  "của nhau, cặp bản ghi chỉ lên 100 khi họ tên gần như y hệt và cùng quê, thêm cùng năm hy sinh thì "
                  "gần như chắc chắn một người. Cặp bài ↔ bản ghi vẫn để người xem vì cần báo cho người đăng.",
        "basis": ["Dữ liệu 30/11/2026: 190 cặp 100 điểm chờ duyệt, trong đó 51 cặp bản ghi cùng nguồn và 14 cặp "
                  "bài Facebook đăng lại",
                  "Nạp file bài #211 (51.877 bản ghi): lượt quét chạy ~4 giờ, 95 cặp cùng nguồn 100 điểm nằm chờ "
                  "đến cuối lượt mới gộp → chuyển sang gộp ngay khi chấm",
                  "Sau khi nạp bài #211: ~450 cặp 100 điểm giữa các danh sách mộ khác nguồn (293 cặp file 600.000 mộ "
                  "↔ file bài #211, 105 cặp ↔ danh sách đọc từ ảnh…) — chủ dự án quyết định tự gộp loại này "
                  "(01/12/2026)"],
        "kind": "nghiep_vu", "where": "matching/services.py::auto_merge_reason",
    },
    "M26": {
        "title": "Năm hy sinh chỉ cho lệch tới 2 năm",
        "effect": "Lệch 0 năm = 1,0; 1 = 0,8; 2 = 0,4; hơn 2 năm = 0 và tính là mâu thuẫn cứng. Trọng số 15.",
        "reason": "Năm hy sinh có ở 80–100% bản ghi và ít sai hơn năm sinh; chỉ lệch khi ghi theo ngày báo tử "
                  "hoặc nhầm năm. Lệch hơn 2 năm gần như chắc chắn là người khác.",
        "basis": ["Dữ liệu: năm hy sinh có ở 79,5% danh sách mộ, 100% chinhsachquandoi, 98,7% nguoiduado"],
        "kind": "du_lieu", "where": "matching/scoring.py::DEATH_YEAR_SIM",
    },
    "M25": {
        "title": "Cùng họ, cùng tên nhưng khác tên đệm là người khác",
        "effect": "Hai bên đều ghi tên đệm, cùng họ và tên chính nhưng tên đệm khác nhau (Văn / Đình / Hữu / Thị): "
                  "độ giống tên tối đa 0,6 → điểm tối đa 40. Một bên không ghi tên đệm, hoặc tên đệm bên này nằm "
                  "trong bên kia (\"Văn Hữu\" / \"Hữu\"), vẫn coi là gần giống (luật M03).",
        "reason": "Họ và tên chính của người Việt trùng rất nhiều, nên tên đệm là phần phân biệt người. So chuỗi "
                  "thông thường cho \"Nguyễn Văn Sơn\" và \"Nguyễn Đình Sơn\" giống ~80% nên trước đây lọt hàng chờ.",
        "basis": ["Điều 26 Bộ luật Dân sự 2015 (họ, chữ đệm, tên)",
                  "Dữ liệu: 438 bản ghi \"Nguyễn Văn An\"; phần lớn cặp chờ duyệt sai là khác tên đệm"],
        "kind": "du_lieu", "where": "matching/scoring.py::_middle_differs",
    },
    "M07": {
        "title": "Năm hợp lệ trong khoảng 1880 – năm hiện tại",
        "effect": "Từ chối năm ngoài khoảng khi đăng bài; bộ trích xuất chỉ nhận năm 1880–2029.",
        "reason": "Loại số nhầm là năm (số mộ, số hiệu đơn vị). Liệt sĩ sớm nhất trong dữ liệu là thời chống Pháp.",
        "basis": ["Phạm vi các cuộc kháng chiến: chống Pháp (1945–1954), chống Mỹ (1955–1975), "
                  "bảo vệ biên giới (1979–1989)"],
        "kind": "lich_su", "where": "community/serializers.py::PostSerializer.validate; matching/extract.py::_YEAR4",
    },
    # ------------------------------------------------------------------ so khớp: địa danh
    "M08": {
        "title": "Quy đổi tên tỉnh cũ sang 34 tỉnh hiện hành",
        "effect": "Mọi tên tỉnh (63 tỉnh trước 2025, tên viết tắt, tên hợp nhất cũ) được quy về mã tỉnh mới để lọc ứng viên.",
        "reason": "Thân nhân ghi quê theo tên thời liệt sĩ nhập ngũ (Hà Nam Ninh, Hải Hưng…), "
                  "còn người dùng hôm nay chọn tỉnh mới. Không quy đổi thì hai bên không bao giờ gặp nhau.",
        "basis": [NQ_202, NQ_1975],
        "kind": "phap_ly", "where": "matching/places.py",
    },
    "M09": {
        "title": "Cùng tỉnh mới nhưng khác tỉnh cũ thì coi là khác nơi",
        "effect": "Độ giống tỉnh = 0,3 thay vì 1,0 (VD Thái Bình và Hưng Yên, nay cùng là Hưng Yên).",
        "reason": "Liệt sĩ hy sinh trước 2025 nên quê ghi theo tỉnh cũ. Hai tỉnh cũ khác nhau là hai quê khác nhau, "
                  "dù năm 2025 đã sáp nhập.",
        "basis": [NQ_202 + " — VD Thái Bình nhập vào Hưng Yên, Hà Nam + Nam Định nhập vào Ninh Bình"],
        "kind": "phap_ly", "where": "matching/scoring.py::_province_sim",
    },
    "M10": {
        "title": "Tên tỉnh hợp nhất thời 1976 ứng với nhiều tỉnh cũ",
        "effect": "\"Hà Nam Ninh\" khớp với Hà Nam, Nam Định và Ninh Bình; \"Nghệ Tĩnh\" khớp Nghệ An, Hà Tĩnh…",
        "reason": "Nhiều liệt sĩ hy sinh 1976–1989 (biên giới phía Bắc, Tây Nam) có quê ghi theo tên tỉnh hợp nhất.",
        "basis": [NQ_1975, "Danh sách 20 tỉnh hợp nhất và năm tách: xem HISTORIC_PROVINCES"],
        "kind": "lich_su", "where": "matching/places.py::_HISTORIC, _HISTORIC_MEMBERS",
    },
    "M11": {
        "title": "Hà Tây được coi là cùng tỉnh cũ với Hà Nội",
        "effect": "Không phạt khi một bên ghi Hà Tây, bên kia ghi Hà Nội.",
        "reason": "Hà Tây đã nhập vào Hà Nội từ 2008; người khai sau 2008 thường ghi Hà Nội.",
        "basis": ["Nghị quyết 15/2008/QH12 về điều chỉnh địa giới hành chính Hà Nội (hiệu lực 01/08/2008)"],
        "kind": "phap_ly", "where": "matching/places.py::OLD_PROVINCE_OF",
    },
    "M12": {
        "title": "Không dùng \"Gia Định\" làm tên tỉnh",
        "effect": "Bỏ \"Gia Định\" khỏi bảng tên tỉnh cũ.",
        "reason": "Sau khi bỏ dấu, \"gia đình\" (người thân) = \"gia định\" (tỉnh cũ), xuất hiện trong gần như mọi bài.",
        "basis": ["Đặc điểm bỏ dấu tiếng Việt; đo trên 500 bài nhóm Facebook"],
        "kind": "du_lieu", "where": "matching/places.py::_OLD",
    },
    # ------------------------------------------------------------------ so khớp: đơn vị, nghĩa trang
    "M13": {
        "title": "Quy đổi phiên hiệu đơn vị về một dạng, so theo từng cấp",
        "effect": "\"Trung đoàn 24\" = \"E24\"; Sư đoàn = F, Tiểu đoàn = D, Đại đội = C, Quân khu = QK, Binh trạm = BT, "
                  "\"Đoàn 559\" (hoặc ô chỉ ghi \"559\") = doan559, \"Huyện đội Vĩnh Linh\" = hd:vinh linh, "
                  "hòm thư \"HT 810 860 A10 S21 Y27 C41\" = ht810, ht860, c41 và cả chuỗi (khác số hòm thư "
                  "không tính là mâu thuẫn vì hòm thư đổi theo thời gian). "
                  "Trùng một phiên hiệu = 1,0 (trọng số 15); cùng cấp khác số = 0 và là mâu thuẫn; "
                  "chỉ khác cấp (E24 với F304) = không so được, không cộng không trừ.",
        "reason": "Cùng một đơn vị được ghi đầy đủ hoặc ký hiệu tắt tùy người khai.",
        "basis": ["Quy ước ký hiệu phiên hiệu đơn vị trong Quân đội nhân dân thời chiến "
                  "(f = sư đoàn, e = trung đoàn, d = tiểu đoàn, c = đại đội)"],
        "kind": "nghiep_vu", "where": "matching/normalize.py::unit_codes",
    },
    "M14": {
        "title": "Bỏ từ chung trong tên nghĩa trang trước khi so",
        "effect": "Bỏ \"nghĩa trang\", \"liệt sĩ\", \"quốc gia\", \"tỉnh\", \"huyện\"… rồi mới so.",
        "reason": "Không bỏ thì \"Nghĩa trang liệt sĩ A\" và \"Nghĩa trang liệt sĩ B\" giống nhau tới 70%.",
        "basis": ["Dữ liệu: 100% bản ghi danh sách mộ có cột nghĩa trang, gần như tất cả bắt đầu bằng \"Nghĩa trang\""],
        "kind": "du_lieu", "where": "matching/scoring.py::_cemetery_sim",
    },
    # ------------------------------------------------------------------ so khớp: công thức tổng
    "M15": {
        "title": "Trường thiếu không cộng, không trừ",
        "effect": "Chỉ tính trung bình có trọng số trên các trường CẢ HAI bên đều có.",
        "reason": "Thân nhân thường chỉ biết vài thông tin; thiếu không có nghĩa là sai.",
        "basis": ["Dữ liệu: chỉ 17,7% bản ghi có quê quán, 5,5% có đơn vị, 42,8% có năm sinh"],
        "kind": "du_lieu", "where": "matching/scoring.py::score",
    },
    "M16": {
        "title": "Hệ số độ phủ: ít bằng chứng thì giảm điểm",
        "effect": "Điểm × (0,6 + 0,4 × min(1, tổng trọng số có mặt / 60)).",
        "reason": "Hai bên chỉ có tên + năm mà trùng thì chưa chắc bằng hai bên có đủ 6 trường mà trùng.",
        "basis": ["Nguyên tắc so khớp bản ghi (record linkage): độ tin cậy tăng theo số trường độc lập cùng khớp"],
        "kind": "nghiep_vu", "where": "matching/scoring.py::score",
    },
    "M17": {
        "title": "Tên giống dưới 70% thì điểm tối đa 40",
        "effect": "Chặn trên 40 điểm.",
        "reason": "Khác tên thì các trường khác trùng (cùng tỉnh, cùng năm) chỉ là trùng hợp.",
        "basis": ["Tên là trường định danh chính (trọng số 35/100)"],
        "kind": "nghiep_vu", "where": "matching/scoring.py::NAME_CAP",
    },
    "M18": {
        "title": "Chỉ trùng mỗi tên thì điểm tối đa 45",
        "effect": "Chặn trên 45 điểm (dưới ngưỡng hàng chờ 60).",
        "reason": "Tên phổ biến trùng với hàng trăm người.",
        "basis": ["Dữ liệu: 438 bản ghi tên \"Nguyễn Văn An\""],
        "kind": "du_lieu", "where": "matching/scoring.py::NAME_ONLY_CAP",
    },
    "M19": {
        "title": "Tên + một mốc năm chưa đủ: điểm tối đa 55",
        "effect": "Nếu không có bằng chứng mạnh (quê, đơn vị, cha mẹ, nghĩa trang) và chưa trùng cả 2 mốc năm "
                  "thì chặn ở 55 điểm.",
        "reason": "\"Nguyễn Văn An, hy sinh 1972\" vẫn trùng với rất nhiều người.",
        "basis": ["Dữ liệu: 50 bản ghi \"Nguyễn Văn An\" hy sinh đúng năm 1972"],
        "kind": "du_lieu", "where": "matching/scoring.py::WEAK_EVIDENCE_CAP",
    },
    "M20": {
        "title": "Mâu thuẫn mạnh thì nhân 0,75",
        "effect": "Năm sinh lệch quá 5 năm, hoặc khác tỉnh hoàn toàn: điểm × 0,75.",
        "reason": "Đây là dấu hiệu mạnh của hai người khác nhau, nhưng không loại hẳn vì dữ liệu có thể ghi sai.",
        "basis": ["Đặc điểm nghiệp vụ: một mâu thuẫn chưa đủ để kết luận vì dữ liệu thời chiến hay sai"],
        "kind": "nghiep_vu", "where": "matching/scoring.py::score",
    },
    "M24": {
        "title": "Mâu thuẫn nhiều hơn bằng chứng thì điểm tối đa 55",
        "effect": "Đếm mâu thuẫn cứng (năm sinh lệch > 5, năm hy sinh lệch > 2, khác tỉnh hoàn toàn, khác huyện, cùng cấp đơn vị khác số hiệu, khác tên cha mẹ) "
                  "và mềm (cùng tỉnh mới khác tỉnh cũ, tính nửa). Nếu số bằng chứng mạnh không vượt số mâu thuẫn "
                  "thì chặn ở 55 (dưới hàng chờ 60, vẫn hiện khi quét kỹ ngưỡng 50).",
        "reason": "Bộ dữ liệu đánh giá cho thấy cặp cùng tên + cùng năm nhưng khác huyện, khác trung đoàn vẫn "
                  "được 85 điểm. Khác nghĩa trang KHÔNG tính là mâu thuẫn vì hài cốt có thể đã được quy tập nơi khác. "
                  "Khác tỉnh cũ chỉ tính nửa vì người khai sau 01/07/2025 có thể đã ghi theo tên tỉnh mới.",
        "basis": ["Kết quả evaluate_matching: trước luật này 4/12 cặp khác người lọt ngưỡng 60 (precision 0,75)",
                  NQ_202, "Hoạt động tìm kiếm, quy tập hài cốt liệt sĩ (mộ có thể được di chuyển)"],
        "kind": "du_lieu", "where": "matching/scoring.py::conflicts, CONFLICT_CAP",
    },
    "M21": {
        "title": "Ngưỡng điểm",
        "effect": "< 30: không lưu; 30–59: điểm thấp (không làm phiền ai); ≥ 60: vào hàng chờ duyệt; "
                  "quét kỹ dùng 50; hai bản ghi nguồn nghi trùng cần ≥ 85.",
        "reason": "Cân bằng giữa bỏ sót (thân nhân mất cơ hội) và báo nhầm (làm phiền, gây hy vọng sai).",
        "basis": ["Đo bằng bộ dữ liệu đánh giá: python manage.py evaluate_matching (xem BAO_CAO_TUAN.md)"],
        "kind": "du_lieu", "where": "config/settings.py::MATCHING",
    },
    "M22": {
        "title": "Gộp hai bản ghi nguồn cần cùng quê và họ tên gần như giống hệt",
        "effect": "Cặp bản ghi–bản ghi chỉ vào hàng chờ khi tên ≥ 0,95, cùng tỉnh hoặc cùng huyện, không mâu thuẫn huyện.",
        "reason": "Gộp nhầm hai liệt sĩ khác nhau làm sai lệch dữ liệu gốc — tệ hơn bỏ sót một cặp trùng.",
        "basis": ["Dữ liệu: khoảng 1.470 cặp nghi trùng được phát hiện giữa các nguồn"],
        "kind": "du_lieu", "where": "matching/pipeline.py::process_dirty",
    },
    "M23": {
        "title": "Cặp đã từ chối chỉ mở lại khi điểm tăng ≥ 10",
        "effect": "Không đưa lại cặp người duyệt đã từ chối, trừ khi có thêm thông tin làm điểm tăng rõ rệt.",
        "reason": "Tôn trọng quyết định của người duyệt; tránh làm họ duyệt lại cùng một cặp nhiều lần.",
        "basis": ["Quy trình kiểm duyệt có con người tham gia (human-in-the-loop)"],
        "kind": "nghiep_vu", "where": "matching/pipeline.py::REJECT_REOPEN_DELTA",
    },
    # ------------------------------------------------------------------ quy tắc duyệt
    "D01": {
        "title": "Mọi bài đăng phải được duyệt trước khi công khai",
        "effect": "Bài mới ở trạng thái \"Chờ kiểm duyệt\"; chỉ bài đã duyệt mới hiện công khai và vào so khớp.",
        "reason": "Ngăn tin giả, lừa đảo \"chỉ mộ lấy tiền\", lộ thông tin cá nhân trước khi người khác thấy.",
        "basis": ["Nghị định 147/2024/NĐ-CP về quản lý, cung cấp, sử dụng dịch vụ Internet và thông tin trên mạng "
                  "(trách nhiệm ngăn chặn, gỡ bỏ thông tin vi phạm của bên cung cấp dịch vụ)"],
        "kind": "phap_ly", "where": "community/views.py::PostViewSet.perform_create; settings.POST_PREMODERATION",
    },
    "D02": {
        "title": "Sửa bài đã duyệt thì phải duyệt lại",
        "effect": "Người dùng sửa bài → trạng thái về \"Chờ kiểm duyệt\".",
        "reason": "Chặn cách lách: đăng nội dung sạch để được duyệt rồi sửa thành nội dung lừa đảo.",
        "basis": ["Như D01"],
        "kind": "nghiep_vu", "where": "community/views.py::PostViewSet.perform_update",
    },
    "D03": {
        "title": "Từ chối phải ghi lý do",
        "effect": "API trả lỗi nếu từ chối mà không có ghi chú; lý do được gửi tới người đăng.",
        "reason": "Người đăng (thường là người cao tuổi) cần biết sửa gì; tránh duyệt tùy tiện.",
        "basis": ["Nguyên tắc minh bạch; mọi thao tác ghi nhật ký (AuditLog)"],
        "kind": "nghiep_vu", "where": "community/mod_api.py::ModPostViewSet.review",
    },
    "D04": {
        "title": "Gắn cờ nghi lừa đảo theo từ khóa",
        "effect": "Bài/bình luận chứa \"chuyển khoản\", \"đặt cọc\", \"lệ phí\", \"ngoại cảm\", \"STK\"… được gắn cờ "
                  "để người duyệt xem kỹ; app luôn hiện cảnh báo không chuyển tiền.",
        "reason": "Lừa đảo \"tìm mộ bằng ngoại cảm\", thu phí chỉ mộ là thủ đoạn phổ biến nhắm vào thân nhân liệt sĩ.",
        "basis": ["Điều 174 Bộ luật Hình sự 2015 (tội lừa đảo chiếm đoạt tài sản)",
                  "Cảnh báo của cơ quan chức năng về lừa đảo tìm mộ liệt sĩ, ngoại cảm"],
        "kind": "phap_ly", "where": "matching/normalize.py::SCAM_KEYWORDS",
    },
    "D05": {
        "title": "Không công khai thông tin liên hệ",
        "effect": "Số điện thoại, email, địa chỉ chỉ người kiểm duyệt thấy; che dữ liệu cá nhân trước khi gửi AI.",
        "reason": "Thân nhân liệt sĩ là đối tượng bị kẻ gian nhắm tới; lộ số điện thoại là bị gọi lừa.",
        "basis": [ND_13, LUAT_BVDLCN],
        "kind": "phap_ly", "where": "community/serializers.py (contact_info write_only); matching/normalize.py::redact_pii",
    },
    "D06": {
        "title": "Kết quả khớp phải được người duyệt xác nhận trước khi báo",
        "effect": "Máy chỉ đưa cặp vào hàng chờ; chỉ người duyệt mới gửi thông báo. Thông báo ghi rõ "
                  "\"GỢI Ý, CHƯA XÁC MINH\".",
        "reason": "Báo nhầm \"đã tìm thấy mộ\" gây tổn thương lớn cho gia đình.",
        "basis": ["Pháp lệnh Ưu đãi người có công với cách mạng số 02/2020/UBTVQH14 và Nghị định 131/2021/NĐ-CP: "
                  "xác định danh tính hài cốt liệt sĩ là việc của cơ quan nhà nước — hệ thống chỉ gợi ý"],
        "kind": "phap_ly", "where": "matching/services.py::send_notification",
    },
    "D07": {
        "title": "Chỉ kết nối liên hệ khi các bên đều đồng ý",
        "effect": "Mỗi bên bấm \"Đồng ý chia sẻ liên hệ\"; đủ đồng ý thì người kiểm duyệt mới chuyển liên hệ.",
        "reason": "Chia sẻ dữ liệu cá nhân cho bên thứ ba cần sự đồng ý của chủ thể dữ liệu.",
        "basis": [ND_13 + " — Điều 11 (sự đồng ý của chủ thể dữ liệu)", LUAT_BVDLCN],
        "kind": "phap_ly", "where": "matching/services.py::give_consent; community/contact.py",
    },
    "D08": {
        "title": "Người dùng xóa được tài khoản và toàn bộ dữ liệu của mình",
        "effect": "Xóa tài khoản kéo theo bài, bình luận, thông báo.",
        "reason": "Quyền xóa dữ liệu của chủ thể dữ liệu.",
        "basis": [ND_13 + " — Điều 9 (quyền của chủ thể dữ liệu)"],
        "kind": "phap_ly", "where": "community/views.py::MeView.destroy",
    },
    "D09": {
        "title": "Dữ liệu chưa rõ nguồn gốc gắn nhãn \"chưa xác minh\"",
        "effect": "Danh sách mộ ~600.000 dòng từ file Excel gắn nguồn \"cộng đồng\", trạng thái chưa xác minh.",
        "reason": "Chưa xác nhận file là của cơ quan nhà nước; người dùng cần biết mức tin cậy.",
        "basis": ["Nguyên tắc ghi nguồn gốc dữ liệu (data provenance)"],
        "kind": "nghiep_vu", "where": "matching/management/commands/import_mo_liet_si.py",
    },
    "D10": {
        "title": "Yêu cầu liên hệ từ kết quả tìm kiếm đi qua người kiểm duyệt",
        "effect": "Người tìm không thấy số điện thoại; gửi yêu cầu → người đăng đồng ý → người kiểm duyệt chuyển.",
        "reason": "Vừa giúp thân nhân liên lạc được, vừa không để kẻ gian thu thập hàng loạt số điện thoại.",
        "basis": [ND_13, LUAT_BVDLCN, "Giới hạn 5 yêu cầu/ngày/người để chống thu thập hàng loạt"],
        "kind": "phap_ly", "where": "community/contact.py",
    },
    "D11": {
        "title": "Liên hệ theo loại nguồn: dữ liệu sưu tầm chỉ để link bài gốc",
        "effect": "Chỉ BÀI NGƯỜI DÙNG ĐĂNG TRONG APP có nút \"Liên hệ\": người đăng đồng ý → kiểm duyệt chuyển liên lạc "
                  "cho hai bên. Dữ liệu sưu tầm (bản ghi nguoiduado, chinhsachquandoi, bài nhập từ nhóm Facebook, danh "
                  "sách đọc từ ảnh) KHÔNG có nút liên hệ: app đưa nút mở bài/trang gốc để người tìm tự liên hệ ở đó "
                  "(bài Facebook thiếu link bài thì mở trang nhóm). Danh sách mộ Excel không có link: app hiện hướng "
                  "dẫn bước tiếp theo (nghĩa trang, UBND xã, Sở Nội vụ, giấy tờ, ADN).",
        "reason": "Dữ liệu sưu tầm không có người trong app để hỏi ý kiến. Thử nghiệm luồng \"kiểm duyệt nhắn tác giả "
                  "Facebook / gọi cựu chiến binh rồi chuyển số\" cho thấy chỉ cần link bài gốc: người tìm liên hệ trực "
                  "tiếp với người đăng ở nơi họ đã công khai, kiểm duyệt viên không phải làm trung gian. Số điện thoại "
                  "cựu chiến binh khai cho cơ quan nhà nước không có nghĩa là họ đồng ý cho người lạ gọi, nên app "
                  "không chuyển số này.",
        "basis": [ND_13 + " — Điều 11 (sự đồng ý)", LUAT_BVDLCN,
                  "Chính quyền địa phương 2 cấp (tỉnh, xã) từ 01/07/2025; mảng người có công chuyển về Bộ/Sở Nội vụ",
                  "Dữ liệu: 5.178/9.694 bản ghi chinhsachquandoi có SĐT người cung cấp; 0 bản ghi Excel/nguoiduado có"],
        "kind": "phap_ly", "where": "community/contact.py; matching/services.py::give_consent, mark_contact_shared",
    },
    "D17": {
        "title": "Không tự gộp khi hai nguồn ghi KHÁC nhau ở bất kỳ trường nào cả hai cùng có",
        "effect": "Máy chỉ tự gộp hai bản ghi (luật M27 lúc quét, D15 lúc nạp, D16 duyệt hàng loạt) khi mọi trường "
                  "cả hai cùng ghi (họ tên, năm sinh, năm hy sinh, quê, đơn vị, cấp bậc, chức vụ, ngày nhập ngũ, ngày "
                  "hy sinh, lý do và nơi hy sinh, nghĩa trang, vị trí mộ, tên cha, tên mẹ) đều khớp — kể cả với các "
                  "bản ghi đã có trong hồ sơ. Một bên để trống thì không tính. Khác biệt THUẦN CÁCH VIẾT không tính: "
                  "hoa/thường, dấu câu, vị trí dấu thanh (Hoá/Hóa), sỹ/sĩ, viết tắt (NTLS, H1, AT), chữ chỉ cấp hành "
                  "chính, nhãn vị trí mộ, tên tỉnh cũ/mới (Hải Hưng/Hưng Yên), một bên ghi chi tiết hơn và chứa trọn "
                  "bên kia, ngày chỉ ghi năm/tháng hoặc đảo ngày-tháng; lỗi gõ ở đúng một cấp địa danh khi cấp khác "
                  "khớp hẳn (Hộp Đức/Hợp Đức cùng An Thụy, Hải Phòng; chỉ khác dấu hoặc sai một chữ cái); viết "
                  "liền/rời (IAGRAI/Ia Grai); nghĩa trang có tên nằm trọn trong bên kia sau khi bỏ chữ chung (liên "
                  "huyện, quốc gia); đơn vị so theo phiên hiệu (D4 - E174 = D4E174, D2 = Tiểu đoàn 2) và bỏ tên chung "
                  "QĐNDVN; cấp bậc viết dính (H1AT = H1 AT). Vẫn tính là khác: ngày hy sinh, vị trí mộ, năm sinh, cấp "
                  "bậc khác nhau, tên xã khác hẳn (Tân Tiến/Tiên Tiến), họ tên khác dấu. Cặp hai danh sách cộng đồng từ 99 điểm mà "
                  "xung đột nội dung được ĐÓNG, ghi \"Tự đóng: không gộp theo luật D17\" (người duyệt vẫn mở lại được); cặp "
                  "khác vi phạm vào hàng chờ cho người duyệt; "
                  "cặp máy đã gộp trước đó được tách lại (lệnh `approve_confident_duplicates --recheck`).",
        "reason": "Hai bản ghi cùng tên, cùng năm hy sinh nhưng một bên ghi quê/nghĩa trang/ngày hy sinh khác có thể "
                  "là hai người khác nhau, hoặc một nguồn chép sai; máy không phân biệt được nên để người xem. Gộp nhầm "
                  "làm bản ghi tổng hợp sai và ẩn mất một liệt sĩ khỏi tìm kiếm.",
        "basis": ["Đo 09/12/2026 trên 154.897 cặp máy đã gộp: so nguyên văn 77.105 cặp (50%) có trường khác nhau, phần "
                  "lớn chỉ khác cách viết; sau khi bỏ khác biệt cách viết còn 26.790 cặp (17%) khác nội dung: nghĩa "
                  "trang 12.970, quê 7.841, ngày hy sinh 4.072, đơn vị 2.040, vị trí mộ 1.939",
                  "Theo yêu cầu chủ dự án ngày 09/12/2026",
                  "Sửa 17/12/2026 theo yêu cầu chủ dự án (chỉ chặn khi XUNG ĐỘT NỘI DUNG): trong 30.706 cặp từ 99 điểm "
                  "bị chặn, khoảng 7.100 cặp chỉ khác cách viết hoặc gõ sai một chữ (Hộp Đức/Hợp Đức, D4 - E174/D4E174, "
                  "Qđnnvn/Qđndvn), khoảng 7.300 cặp mâu thuẫn thật (ngày hy sinh, vị trí mộ); chạy lại gộp thêm 6.831 cặp",
                  "17/12/2026 theo quyết định chủ dự án: tự đóng là \"không gộp\" 23.873 cặp từ 99 điểm xung đột nội "
                  "dung (nghĩa trang 10.808, ngày hy sinh 4.070, quê 2.786, vị trí mộ 1.938); hàng chờ 48.434 → 24.559"],
        "kind": "nghiep_vu", "where": "matching/conflicts.py, services.py::merge_conflicts, auto_merge_reason",
    },
    "D16": {
        "title": "Tự gộp cặp nghi trùng 99–100 điểm giữa các danh sách cộng đồng",
        "effect": "Cặp hai BẢN GHI nguồn (không có bài đăng tìm mộ) đạt từ 99 điểm, cả hai thuộc nguồn cộng đồng "
                  "(file Excel danh sách mộ, file/ảnh danh sách từ cộng đồng, nguoiduado) được duyệt là trùng và gộp "
                  "thành một bản ghi tổng hợp (luật D15), trừ cặp có trường hai bên ghi khác nhau (luật D17). Cặp "
                  "có nguồn nhà nước, cặp dưới 99 điểm và mọi cặp có bài "
                  "đăng vẫn để người duyệt. Từ 17/12/2026 luật này là một nhánh của tự gộp M27: áp dụng ngay khi chấm, "
                  "khi nạp (D15) và cuối mỗi lượt quét, không phải chạy tay; lệnh `approve_confident_duplicates` (có "
                  "--dry-run) vẫn dùng được để vét lại. Bấm "
                  "\"Không khớp\" ở cặp đã duyệt thì tách lại như thường.",
        "reason": "Sau khi nạp nguồn nghĩa trang có ~32.000 cặp gần giống chờ duyệt, quá nhiều để duyệt tay. Cặp 99–100 "
                  "điểm cùng họ tên, cùng năm hy sinh, quê/nghĩa trang khớp; chỉ chưa tự gộp vì luật M27 đòi khớp "
                  "tuyệt đối (100 điểm). Gộp không xóa dòng nguồn nào nên sai vẫn tách lại được.",
        "basis": ["Đo 08/12/2026: 7.879 cặp ≥ 98,5 điểm giữa hai nguồn cộng đồng; 7.782 không có trường mâu thuẫn, "
                  "97 lệch đơn vị. Xem ngẫu nhiên 10 cặp: 9 rõ là một người (tên, năm, quê trùng, khác cách viết "
                  "địa danh), 1 cặp cùng tên – năm – quê nhưng ở hai nghĩa trang khác nhau",
                  "Theo yêu cầu chủ dự án ngày 08/12/2026"],
        "kind": "nghiep_vu", "where": "matching/services.py::auto_merge_reason, approve_confident_duplicates",
    },
    "D15": {
        "title": "Gộp trùng ngay khi nạp: nhiều nguồn lớn chép lại nhau không làm một liệt sĩ hiện nhiều lần",
        "effect": "Mỗi dòng mới/đổi của BẤT KỲ lệnh nạp nào (file Excel, danh sách đọc từ ảnh, file đính kèm, các "
                  "crawler) được đối chiếu ngay với bản ghi đã có ở mọi nguồn cùng họ tên, cùng năm hy sinh, năm sinh "
                  "không lệch. Đạt điều kiện tự gộp của luật M27 (100 điểm) thì gộp vào chung hồ sơ liệt sĩ ngay lúc "
                  "nạp; gần giống nhưng chưa chắc thì vào hàng chờ duyệt. Dòng nguồn KHÔNG bị xóa: tìm kiếm chỉ hiện "
                  "một bản ghi ĐẠI DIỆN (đã xác minh > nguồn nhà nước > ghi nhiều thông tin nhất > nạp trước) và là "
                  "bản ghi TỔNG HỢP: trường bản ghi đại diện để trống (năm sinh, quê, đơn vị, vị trí mộ…) được điền "
                  "từ nguồn khác cùng hồ sơ, có ghi rõ lấy từ nguồn nào, và tìm được theo cả các trường đó; các "
                  "nguồn còn lại hiện ở mục \"Nguồn khác cùng ghi nhận\". Danh sách mộ của cùng một nghĩa trang: cùng "
                  "nghĩa trang + cùng năm sinh được coi như cùng quê khi dọn trùng.",
        "reason": "Danh sách mộ được chép lại qua nhiều nơi: 25.441 / 43.303 bản ghi đọc từ ảnh (59%) đã có ở nguồn "
                  "khác, chủ yếu file Excel 600.000 mộ. Đợi lượt quét so khớp mới phát hiện thì giữa chừng tìm kiếm "
                  "hiện một người nhiều lần, mỗi lần gộp lại bắt cả hồ sơ quét lại, và hàng chờ ngập cặp trùng. File "
                  "Excel chỉ 17% ghi quê nhưng 100% ghi nghĩa trang, nên phải dùng nghĩa trang để nhận ra trùng; thêm "
                  "năm sinh vì một nghĩa trang lớn có thể có hai người trùng họ tên và năm hy sinh. Giữ mọi dòng nguồn "
                  "vì nhiều nguồn cùng ghi nhận là căn cứ xác minh.",
        "basis": ["Đo 03/12/2026: 43.303 bản ghi từ ảnh; 3.866 trùng trong chính nguồn ảnh (cùng danh sách đăng ở "
                  "nhiều bài), 25.441 trùng nguồn khác (24.240 với file Excel)"],
        "kind": "nghiep_vu", "where": "matching/importing.py::RecordSync.finish, pipeline.py::dedupe_on_import, "
                                      "services.py::refresh_primary",
    },
    "D14": {
        "title": "Chỉ gộp hồ sơ khi đã XÁC MINH; không khớp thì tách lại và báo lại",
        "effect": "Duyệt và gửi thông báo cho cặp có bài đăng (gia đình tìm mộ ↔ thông tin mộ) chỉ là GỢI Ý: hai bên "
                  "vẫn là hai mục riêng, chưa gộp hồ sơ. Nút \"Xác minh khớp\" (bắt buộc ghi căn cứ: đối chiếu "
                  "Cổng thông tin liệt sĩ / Sở LĐ-TB&XH, gia đình xác nhận qua giấy báo tử…) mới gộp hai bên vào một "
                  "hồ sơ liệt sĩ. Sau khi duyệt / báo / gộp mà đối chiếu thấy KHÔNG khớp: bấm \"Không khớp\" (bắt "
                  "buộc ghi lý do) -> tách khỏi hồ sơ, cặp chuyển \"từ chối\", người đã nhận thông báo được báo lại. "
                  "Riêng hai bản ghi nguồn trùng nhau (cùng một mộ chép ở hai danh sách) thì duyệt = xác nhận trùng, "
                  "gộp ngay; tự gộp trùng chắc chắn theo luật M27.",
        "reason": "Điểm khớp cao chưa chứng minh là cùng một người; gộp sớm làm hồ sơ sai và các lần so khớp sau dùng "
                  "thông tin gộp sai đó. Thân nhân cần biết khi gợi ý đã báo hóa ra sai.",
        "basis": ["Yêu cầu của chủ dự án (02/12/2026)"],
        "kind": "nghiep_vu", "where": "matching/services.py::approve, verify, reject",
    },
    "D13": {
        "title": "File danh sách đính kèm / chia sẻ trong bài: tự tải, nạp nếu có ích, không nhân đôi",
        "effect": "Bài đã duyệt có link Google Sheets / Google Drive / .xlsx / .csv, hoặc người đăng tải file lên: hệ "
                  "thống tự tải (tối đa 30 MB), đọc MỌI sheet có cột họ tên; có từ 3 dòng trở lên thì nạp thành bản "
                  "ghi nguồn \"Đóng góp cộng đồng – file danh sách đính kèm bài đăng\", CHƯA XÁC MINH. Không nạp dòng "
                  "đã có ở nguồn khác (cùng họ tên + năm sinh + năm hy sinh) hay lặp trong file. Bài có cả ảnh và file "
                  "cùng nội dung: giữ dòng trong file, bỏ bản ghi máy đọc từ ảnh của bài đó. PDF/Word chỉ lưu lại.",
        "reason": "Người đăng thường tự tổng hợp danh sách lớn rồi chia sẻ link (VD bài #211: ~75.000 dòng, 20 sheet); "
                  "crawler chỉ lấy chữ và ảnh nên bỏ sót. File gõ sẵn chính xác hơn chữ máy đọc từ ảnh, nên được ưu "
                  "tiên khi trùng. Chỉ tải file của bài đã duyệt để không nạp dữ liệu từ bài rác.",
        "basis": [ND_13 + " — file có thể chứa thông tin thân nhân; chỉ dùng phần thông tin liệt sĩ",
                  "Chỉ đọc bảng tính bằng openpyxl/CSV (không chạy macro), giới hạn dung lượng"],
        "kind": "nghiep_vu", "where": "matching/attachments.py",
    },
    "D12": {
        "title": "Đọc ảnh bài đăng bằng AI: chỉ dùng ảnh đọc rõ, có thông tin liệt sĩ",
        "effect": "DeepSeek đọc từng ảnh một lần: phân loại (giấy báo tử, lý lịch, bia mộ, danh sách…), bỏ ảnh mờ "
                  "hoặc không có thông tin. Bài CUNG CẤP / bài có tiêu đề \"danh sách\": mỗi liệt sĩ đọc được thành "
                  "bản ghi nguồn cộng đồng, CHƯA XÁC MINH. Bài TÌM MỘ: chỉ bổ sung ô trống bằng giấy tờ của người "
                  "trùng tên với bài, và chỉ các trường mà các giấy tờ thống nhất. Bỏ người chỉ có một chữ tên "
                  "hoặc chỉ có tên.",
        "reason": "Nhiều bài chỉ có ảnh (giấy báo tử, ảnh bia mộ, danh sách nghĩa trang); bộ luật chữ không đọc "
                  "được. Máy có thể đọc sai nên dữ liệu từ ảnh luôn gắn nhãn chưa xác minh, người duyệt xem được "
                  "chữ máy đọc cạnh ảnh gốc.",
        "basis": [ND_13 + " — ảnh gửi nguyên vẹn sang dịch vụ AI bên ngoài, cần nêu trong chính sách dữ liệu",
                  "Thử trên 9 ảnh thật: 9/9 đọc được; giấy tờ của hai người khác nhau trong cùng bài được tách riêng"],
        "kind": "nghiep_vu", "where": "matching/image_reader.py",
    },
}


def explain(rule_ids) -> list[dict]:
    """Mã luật -> lời giải thích đầy đủ (giữ thứ tự, bỏ trùng)."""
    out = []
    for rid in dict.fromkeys(rule_ids or []):
        base_id, _, extra = rid.partition(":")
        r = RULES.get(base_id)
        if not r:
            continue
        item = {"id": base_id, "kind_label": KIND_LABELS[r["kind"]], **r}
        if base_id == "M10" and extra in HISTORIC_PROVINCES:
            name, period, members = HISTORIC_PROVINCES[extra]
            item["detail"] = f"Tỉnh {name} tồn tại {period}, gồm {members}."
        out.append(item)
    return out


def catalog() -> list[dict]:
    return [{"id": k, "kind_label": KIND_LABELS[v["kind"]], **v} for k, v in RULES.items()]
