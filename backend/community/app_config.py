"""Cấu hình app do MÁY CHỦ quyết định, để sau khi phát hành có thể thay đổi mà không cần ra bản app mới.

App gọi GET /api/app-config/ mỗi lần mở:
- min_version_code: app cũ hơn mức này phải cập nhật (chặn dùng tiếp, mở link cập nhật).
- latest_version_code: có bản mới hơn thì nhắc nhẹ.
- update_url: link Google Play (hoặc file APK) để cập nhật.
- announcement: thông báo chung hiện trên màn hình chính (để trống = không hiện).
- post_tips: lời khuyên khi đăng bài (sửa được bất cứ lúc nào).

Sửa trên trang /admin/ -> "Trạng thái tác vụ" -> khóa "app_config" (JSON), các khóa không ghi sẽ dùng mặc định.
"""
DEFAULTS = {
    "min_version_code": 1,
    "latest_version_code": 1,
    "update_url": "https://play.google.com/store/apps/details?id=vn.timmolietsi.app",
    "announcement": "",
    "post_tips": [
        "Điền vào các ô có sẵn thay vì gom hết vào phần mô tả: mỗi ô một thông tin giúp hệ thống so khớp nhanh và chính xác.",
        "Ghi họ tên đầy đủ, có dấu (VD: Nguyễn Văn An). Nếu có tên gọi khác, ghi vào ô \"Tên gọi khác\".",
        "Năm ghi đủ 4 chữ số (1972). Không nhớ chính xác thì ghi năm gần đúng và nói rõ trong phần mô tả.",
        "Quê quán ghi theo xã – huyện – tỉnh; tên tỉnh cũ (Hà Nam Ninh, Nghệ Tĩnh, Hải Hưng…) vẫn dùng được.",
        "Đơn vị ghi ngắn gọn như trên giấy tờ: E24, F304, Trung đoàn 48…",
        "Có giấy báo tử, bằng Tổ quốc ghi công? Hãy CHÉP LẠI các dòng chữ quan trọng, đừng chỉ chụp ảnh: máy đọc chữ "
        "chính xác hơn đọc ảnh.",
        "Đã điền đủ các ô chính (họ tên, năm, quê, đơn vị) thì phần mô tả chỉ cần kể thêm điều chưa có ô để ghi.",
        "Không ghi số điện thoại, số tài khoản trong bài. Người kiểm duyệt sẽ kết nối các bên khi cả hai đồng ý.",
    ],
}


def get_config() -> dict:
    from matching.models import JobState
    cfg = dict(DEFAULTS)
    st = JobState.objects.filter(key="app_config").first()
    if st and isinstance(st.value, dict):
        cfg.update({k: v for k, v in st.value.items() if k in DEFAULTS})
    return cfg
