from django.test import SimpleTestCase

from matching.normalize import norm, norm_name, province_keys, redact_pii, scam_hits, unit_codes


class NormalizeTests(SimpleTestCase):
    def test_strip_accents(self):
        self.assertEqual(norm("Nguyễn Văn Đức"), "nguyen van duc")

    def test_name_prefix(self):
        self.assertEqual(norm_name("Liệt sĩ Trần Văn An"), "tran van an")

    def test_province_merge_2025(self):
        self.assertEqual(province_keys("xã Hải Anh, huyện Hải Hậu, tỉnh Nam Định"), {"ninh-binh"})
        self.assertEqual(province_keys("Quảng Bình"), {"quang-tri"})

    def test_historic_province(self):
        self.assertEqual(province_keys("Hà Nam Ninh"), {"ninh-binh"})
        self.assertEqual(province_keys("quê Nghệ Tĩnh"), {"nghe-an", "ha-tinh"})

    def test_units(self):
        self.assertEqual(unit_codes("Trung đoàn 24, Sư đoàn 10"), {"e24", "f10"})
        self.assertEqual(unit_codes("E24 F10"), {"e24", "f10"})

    def test_redact(self):
        out = redact_pii("Liên hệ 0912 345 678 hoặc a.b@gmail.com, địa chỉ: 12 Lê Lợi")
        self.assertNotIn("0912", out)
        self.assertNotIn("gmail", out)
        self.assertNotIn("Lê Lợi", out)

    def test_scam(self):
        self.assertTrue(scam_hits("Tôi biết mộ, chuyển khoản 2 triệu đặt cọc"))
        self.assertFalse(scam_hits("Xin chia buồn cùng gia đình"))

    def test_comrade_prefix(self):
        self.assertEqual(norm_name("Đ/c Nguyễn Huế"), "nguyen hue")
        self.assertEqual(norm_name("Liệt sĩ: Cao Như Hà"), "cao nhu ha")

    def test_old_provinces(self):
        from matching.normalize import old_province_keys
        self.assertEqual(old_province_keys("Kiến Xương, Thái Bình"), {"thai binh"})
        self.assertEqual(old_province_keys("Hà Nam Ninh"), {"ha nam", "nam dinh", "ninh binh"})
        self.assertEqual(old_province_keys("Thừa Thiên Huế"), {"hue"})

    def test_family_word_is_not_a_province(self):
        self.assertEqual(province_keys("gia đình cháu ở Lạc Sơn, Hòa Bình"), {"phu-tho"})
