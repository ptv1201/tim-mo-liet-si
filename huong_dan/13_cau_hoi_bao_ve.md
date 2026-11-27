# Bài 13 – Câu hỏi hội đồng và cách trả lời

Cách luyện: đọc câu hỏi, **che phần trả lời**, tự nói thành tiếng trong khoảng 1 phút, rồi mới so với gợi ý. Mỗi câu có ghi bài liên quan để ôn lại.

Nguyên tắc chung khi trả lời:
1. **Trả lời thẳng câu hỏi trước**, giải thích sau.
2. Có ví dụ cụ thể thì đưa ví dụ: "Nguyễn Văn An", "Thái Bình – Hưng Yên", "98,7 điểm", "Văn An – Đình An: 40 điểm".
3. **Không biết thì nói thật**, rồi nói mình sẽ tìm hiểu thế nào. Đừng bịa.
4. Gặp câu hỏi về **hạn chế**: thừa nhận, nói lý do mình chọn như vậy, rồi nêu hướng cải tiến. Hội đồng đánh giá cao người hiểu giới hạn của chính mình.

---

## Nhóm 1 – Bài toán và nghiệp vụ

**1. Đề tài của em giải quyết vấn đề gì?** *(Bài 0)*
> Thân nhân liệt sĩ khó tìm mộ vì dữ liệu rải rác, mỗi nguồn viết một kiểu, tên tỉnh đổi qua nhiều thời kỳ. Hệ thống gom hơn 600.000 bản ghi, chuẩn hoá, tự gợi ý các cặp có thể là cùng một liệt sĩ, và để kiểm duyệt viên xác nhận trước khi báo cho thân nhân.

**2. Hệ thống khác gì một trang tìm kiếm bình thường?** *(Bài 6, 7)*
> Có bốn điểm khác: chuẩn hoá (gõ không dấu, tên tỉnh cũ – mới, mã đơn vị); tự so khớp giữa bài tìm mộ và dữ liệu mộ; phát hiện bản ghi bị khai báo trùng; và quy trình kiểm duyệt kèm kết nối liên hệ có sự đồng ý của hai bên.

**3. Nếu máy gợi ý sai thì sao?** *(Bài 5, 7)*
> Không gợi ý nào tự đến tay thân nhân. Kiểm duyệt viên xem so sánh từng trường rồi mới duyệt. Thông báo luôn ghi rõ "gợi ý, chưa xác minh, không chuyển tiền". Việc xác minh chính thức và giám định ADN thuộc cơ quan nhà nước, nằm ngoài phạm vi hệ thống.

**4. Vì sao phải duyệt bài trước khi đăng?** *(Bài 5)*
> Chủ đề nhạy cảm và có nhiều lừa đảo (thu phí chỉ mộ, "ngoại cảm"). Dữ liệu sai vào kho so khớp sẽ sinh gợi ý sai. Vì vậy bài chưa duyệt chỉ tác giả thấy và không được đưa vào so khớp. Sửa bài đã duyệt thì phải duyệt lại.

**5. Vai trò "cựu chiến binh" có quyền gì đặc biệt không?** *(Bài 5)*
> Không. Đó là vai trò người cung cấp thông tin, chỉ để người đọc biết nguồn tin. Quyền hạn nằm ở vai trò hệ thống: người dùng, kiểm duyệt viên, quản trị viên.

---

## Nhóm 2 – Thuật toán so khớp

**6. Trình bày cách máy chấm điểm.** *(Bài 7)*
> Gồm năm bước:
> 1. Chỉ xét các trường cả hai bên đều có.
> 2. Lấy trung bình có trọng số độ giống từng trường (tên 35; tỉnh, năm hy sinh, đơn vị mỗi loại 15; năm sinh 10; huyện, xã, cha mẹ, nghĩa trang mỗi loại 5).
> 3. Nhân với hệ số độ phủ, để hồ sơ ít thông tin không lên điểm cao.
> 4. Đổi ra thang 0–100.
> 5. Áp các luật chặn: chỉ trùng tên tối đa 45; tên kèm một mốc năm tối đa 55; cả hai đều dưới ngưỡng 60 của hàng chờ.
>
> *(Rồi tính tay ví dụ 1: 98,7 điểm, và ví dụ 5 khác tên đệm: 40 điểm.)*

**7. Trọng số và ngưỡng ở đâu ra?** *(Bài 7)*
> Em đặt theo hiểu biết nghiệp vụ: tên phân biệt người rõ nhất, sau đó là quê, rồi năm và đơn vị. Sau đó em điều chỉnh khi chạy thử trên dữ liệu thật, ví dụ thêm luật chặn khi thấy tên phổ biến bị khớp nhầm. Em thừa nhận chưa tối ưu bằng dữ liệu có nhãn. Hướng tiếp theo: dùng các cặp kiểm duyệt viên đã duyệt hoặc từ chối làm đáp án để đo precision, recall, rồi tinh chỉnh; xa hơn có thể học trọng số bằng hồi quy logistic hoặc mô hình Fellegi–Sunter.

**8. Làm sao không phải so với cả 600.000 bản ghi?** *(Bài 7)*
> Em dùng kỹ thuật blocking: tìm ứng viên qua nhiều kênh có chỉ mục (trùng họ tên, cùng tên gọi kèm tỉnh, cùng tên gọi kèm năm gần, tên gần giống trigram), mỗi kênh có giới hạn. Mỗi bài chỉ còn vài trăm ứng viên. Thêm nữa, quét là tăng dần: chỉ phiếu mới hoặc vừa đổi mới được so, và cặp đã chấm mà không đổi thì được dùng lại.

**9. Độ phức tạp thuật toán?** *(Bài 7)*
> So mọi cặp thì là O(n²), khoảng 180 tỷ cặp. Với blocking, mỗi phiếu chỉ chấm một số ứng viên có giới hạn (k), nên chi phí xấp xỉ O(số phiếu thay đổi × k). Mỗi kênh tìm ứng viên dùng chỉ mục nên rất nhanh.

**10. "Nguyễn Văn An" có hàng trăm người, xử lý thế nào?** *(Bài 7)*
> Đó là lý do có luật chặn. Chỉ trùng tên thì tối đa 45 điểm; tên kèm một mốc năm thì tối đa 55. Phải có thêm bằng chứng mạnh như quê, đơn vị, cha mẹ, nghĩa trang, hoặc trùng cả hai mốc năm, thì mới vào hàng chờ.

**11. Tỉnh sáp nhập năm 2025 xử lý ra sao?** *(Bài 6)*
> Em xây bảng ánh xạ 63 tỉnh cũ và các tỉnh lịch sử (Hà Nam Ninh, Nghệ Tĩnh, Hà Bắc…) sang 34 tỉnh mới, đồng thời giữ cả tỉnh cũ. Cùng tỉnh mới nhưng khác tỉnh cũ, ví dụ Thái Bình với Hưng Yên, thì chỉ được 0,3 điểm tỉnh, vì thời đó là hai nơi khác nhau.

**12. Bỏ dấu thì "An" và "Ân" thành một à?** *(Bài 7)*
> Đúng, sau khi bỏ dấu hai tên trùng nhau. Đây là lựa chọn có chủ đích, để chịu được lỗi gõ dấu: người dùng hay gõ không dấu, dữ liệu nguồn có chỗ sai dấu. Các trường khác như năm, quê, đơn vị, cùng với người duyệt sẽ phân biệt. Còn tên khác chữ cái như "An" và "Anh" thì bị giới hạn ở 0,5.

**13. Sao không dùng AI để so khớp luôn cho chính xác?** *(Bài 8)*
> Có bốn lý do: AI tốn tiền cho mỗi lần gọi, chậm, có thể bịa thông tin, và khó giải thích vì sao nó kết luận như vậy. Công thức của em giải thích được từng trường, người duyệt thấy rõ vì sao được điểm đó. AI chỉ dùng hạn chế: đọc văn bản tự do khi form thiếu, và nhận xét tham khảo cho cặp sát ngưỡng. AI không bao giờ quyết định.

---

## Nhóm 3 – Công nghệ và kiến trúc

**14. Vì sao chọn Django?** *(Bài 3)*
> Django có sẵn ORM, xác thực, phân quyền và đặc biệt là trang quản trị tự sinh, nên em tiết kiệm được công làm giao diện kiểm duyệt trên web. Bảo mật mặc định của nó cũng tốt. Python lại mạnh về xử lý dữ liệu, ví dụ thư viện RapidFuzz để đo độ giống chuỗi, openpyxl để đọc Excel.

**15. REST API là gì? App giao tiếp với máy chủ thế nào?** *(Bài 1)*
> REST là phong cách thiết kế API: mỗi tài nguyên có một URL, hành động thể hiện bằng phương thức HTTP. App gửi request HTTPS, dữ liệu dạng JSON, kèm token trong header Authorization.

**16. Clean Architecture là gì? Lợi ích?** *(Bài 11)*
> Chia app thành ba tầng: domain, data, presentation. Phụ thuộc chỉ hướng vào domain, và domain là Kotlin thuần. Lợi ích: kiểm thử use case và ViewModel bằng JUnit thuần với repository giả; đổi cách gọi mạng hay giao diện không ảnh hưởng luật nghiệp vụ; mỗi phần có trách nhiệm rõ ràng.

**17. MVVM khác MVI thế nào?** *(Bài 11)*
> MVVM tách View khỏi ViewModel. MVI thêm luồng dữ liệu một chiều: View chỉ gửi Action; ViewModel cập nhật một State bất biến duy nhất; sự kiện một lần đi qua Effect. Trạng thái nằm ở một chỗ nên dễ đoán, dễ test.

**18. Dependency Injection là gì? Sao không dùng Hilt?** *(Bài 11)*
> DI là đối tượng nhận thứ nó cần từ bên ngoài, không tự tạo. Em làm DI thủ công trong AppContainer, vì quy mô vừa phải, dễ hiểu và không cần thêm thư viện. Đổi sang Hilt chỉ cần sửa file này.

**19. Sao chạy thử dùng SQLite, triển khai dùng PostgreSQL?** *(Bài 2)*
> SQLite nằm trong một file, không cần cài đặt, tiện chạy thử. PostgreSQL chịu được nhiều người dùng đồng thời và có pg_trgm để tìm tên gần giống. Nhờ ORM, đổi giữa hai loại không phải sửa code.

**20. Sao không dùng Elasticsearch để tìm kiếm?** *(Bài 6)*
> Với khoảng 600.000 dòng, chỉ mục của CSDL cộng với pg_trgm đã đủ nhanh, khoảng 0,2 giây, và đỡ phải vận hành thêm một hệ thống. Khi dữ liệu lớn hơn nhiều hoặc cần tìm toàn văn phức tạp thì mới cần.

**21. App có chạy offline được không?** *(Bài 0, 11)*
> Hiện không. App luôn lấy dữ liệu từ máy chủ để dữ liệu luôn mới. Hướng phát triển là thêm bộ nhớ đệm cục bộ bằng Room; nhờ kiến trúc repository, việc này chỉ cần sửa tầng data.

**22. Quét so khớp lâu, làm sao app không bị treo?** *(Bài 9)*
> Máy chủ chạy quét trong luồng nền và trả lời 202 ngay. App hỏi tiến độ định kỳ. Có khoá để chỉ một lượt chạy, có nhịp tim 15 giây để phát hiện khi máy chủ khởi động lại, và có nút dừng an toàn.

**23. Sao không dùng Celery cho tác vụ nền?** *(Bài 9)*
> Hệ thống chạy trên một máy chủ, chỉ admin bấm, tần suất thấp, nên luồng nền kèm khoá và nhịp tim là đủ và đơn giản hơn. Em biết hạn chế: Gunicorn có ba tiến trình, việc chống chạy trùng dựa vào trạng thái lưu trong CSDL, vẫn còn khe rất nhỏ nếu bấm đúng cùng lúc. Khi mở rộng sẽ chuyển sang Celery với Redis, hoặc dùng khoá của CSDL.

---

## Nhóm 4 – Dữ liệu và bảo mật

**24. Dữ liệu lấy từ đâu? Có hợp pháp không?** *(Bài 9)*
> Bốn nguồn: file của chinhsachquandoi.gov.vn, website nguoiduado.vn (thu thập bằng Selenium), một file Excel danh sách mộ, và 500 bài nhóm Facebook để thử nghiệm. Em ghi rõ nguồn gốc từng bản ghi; gắn nhãn chính thống hay cộng đồng; ghi "chưa xác minh" với file chưa rõ nguồn; che dữ liệu cá nhân; không đưa dữ liệu thô lên GitHub. Dữ liệu Facebook chỉ để thử nghiệm, muốn công khai cần sự đồng ý của quản trị nhóm và người đăng.

**25. Nạp lại file thì có bị nhân đôi không?** *(Bài 9)*
> Không. Mỗi dòng có mã nguồn và mã băm nội dung: dòng mới thì thêm, dòng đổi thì cập nhật, dòng giống thì bỏ qua. CSDL có thêm ràng buộc không trùng mã nguồn. Có test kiểm tra cả ba trường hợp.

**26. Số điện thoại người cung cấp có bị lộ không?** *(Bài 4, 12)*
> Không. Serializer công khai loại bỏ các trường đó, kể cả trong nội dung gốc. Chỉ kiểm duyệt viên xem được, và liên hệ chỉ được chuyển khi cả hai bên đồng ý. Có test riêng kiểm tra.

**27. Làm sao đảm bảo người thường không dùng được chức năng kiểm duyệt?** *(Bài 4, 5)*
> Quyền kiểm tra ở máy chủ cho mọi request bằng permission class dựa trên Group của Django. Có test `test_user_cannot_use_mod_or_admin_api`.

**28. Có điểm yếu bảo mật nào em biết?** *(Bài 12)*
> Token của DRF không tự hết hạn; có thể nâng lên JWT có thời hạn. Chưa có đăng nhập hai lớp cho tài khoản quản trị. Chưa có thông báo đẩy Firebase, app đang lấy thông báo qua API.

---

## Nhóm 5 – Kết quả, hạn chế, hướng phát triển

**29. Kết quả đạt được?**
> Nhập được hơn 600.000 bản ghi từ bốn nguồn. Tìm kiếm không dấu khoảng 0,2 giây. Phát hiện khoảng 1.470 cặp nghi trùng, khoảng 2/3 là cùng một người khai báo hai lần. App Android đầy đủ luồng người dùng và kiểm duyệt. Có 90 test backend và 25 test Android.

**30. Hạn chế và hướng phát triển?**
> - Chưa đo precision/recall trên dữ liệu có nhãn → dùng quyết định của kiểm duyệt viên để đo và tinh chỉnh.
> - Chưa có thông báo đẩy (Firebase) → backend đã sẵn sàng, cần thêm cấu hình phía app.
> - Chưa có đăng nhập bằng Google hoặc OTP.
> - Chưa có chế độ offline.
> - Xác minh chính thức và ADN cần phối hợp với cơ quan nhà nước.

---

## Kịch bản demo (theo BAO_CAO.md)

1. Mở app → màn hình tìm kiếm → chọn **Chính thống** → gõ không dấu "nguyen van hoat". *Nói: "gõ không dấu vẫn ra nhờ chuẩn hoá."*
2. Mở một bản ghi → phần **Nguồn của dữ kiện** → **Xem nội dung gốc**. *Nói: "mỗi bản ghi lưu nguồn gốc; số điện thoại người cung cấp đã được ẩn."*
3. Đăng một bài mới → bài ở trạng thái **Chờ kiểm duyệt**. *Nói: "kiểm duyệt trước."*
4. Đăng nhập tài khoản quản trị → **🛡 Duyệt** → duyệt bài vừa đăng.
5. Tab **Cặp khớp** → **Nghi trùng bản ghi** → mở một cặp → bảng so sánh tô màu. *Nói: "điểm giải thích được từng trường."*
6. **Người dùng** → cấp quyền kiểm duyệt cho một tài khoản.

Chuẩn bị trước khi demo: chạy backend, chạy `adb reverse tcp:8000 tcp:8000`, mở sẵn app. Khởi động lại máy ảo nếu bị màn hình trắng.

---

## Bảng thuật ngữ

| Thuật ngữ | Nghĩa ngắn gọn | Bài |
|---|---|---|
| Client / Server | Bên hỏi (app) / bên trả lời (máy chủ) | 1 |
| URL | Địa chỉ trên mạng | 1 |
| HTTP / HTTPS | Ngôn ngữ trao đổi giữa client và server / bản có mã hoá | 1 |
| Request / Response | Yêu cầu / phản hồi | 1 |
| Method (GET, POST…) | Muốn làm gì: lấy, tạo, sửa, xoá | 1 |
| Status code (200, 404…) | Mã cho biết kết quả | 1 |
| JSON | Cách viết dữ liệu dạng chữ | 1 |
| API / REST | Cửa giao tiếp giữa chương trình / một phong cách thiết kế API | 1 |
| Token | "Vé" chứng minh đã đăng nhập | 1 |
| CSDL (database) | Nơi cất dữ liệu lâu dài | 2 |
| Bảng / cột / dòng | Sheet / cột / dòng như Excel | 2 |
| Khoá chính / khoá ngoại | Số định danh / cột trỏ sang bảng khác | 2 |
| Chỉ mục (index) | "Mục lục" giúp tìm nhanh | 2 |
| Transaction | Nhóm thao tác "tất cả hoặc không" | 2 |
| ORM | Viết truy vấn CSDL bằng Python thay vì SQL | 2 |
| Migration | Bản vẽ sửa cấu trúc bảng | 2 |
| Framework | Bộ khung làm sẵn | 3 |
| Decorator | "Nhãn dán" `@…` gắn thêm luật cho hàm | 3 |
| Biến môi trường | Cài đặt nằm ngoài code (mật khẩu, khoá) | 3 |
| Serializer | Người kiểm tra và phiên dịch dữ liệu ↔ JSON | 4 |
| ViewSet / Router | Nhóm thao tác cho một loại dữ liệu / tự sinh đường dẫn | 4 |
| Authentication / Permission | Anh là ai? / Anh có được làm không? | 4 |
| Throttle | Giới hạn số lần gọi | 4 |
| Pagination | Chia trang | 4 |
| RBAC | Phân quyền theo vai trò | 5 |
| Máy trạng thái | Đối tượng chỉ chuyển trạng thái theo đường quy định | 5 |
| AuditLog | Nhật ký ai làm gì, lúc nào | 5 |
| Chuẩn hoá | Đưa mọi cách viết về một dạng chung | 6 |
| Unicode / NFD | Bảng mã chữ toàn cầu / dạng tách chữ và dấu | 6 |
| Regex | Mẫu để tìm chữ | 6 |
| Entity Resolution | Nhận diện các bản ghi cùng chỉ một người | 7 |
| Blocking | Thu hẹp ứng viên trước khi so chi tiết | 7 |
| Levenshtein | Số lần thêm/xoá/sửa ký tự để biến chuỗi này thành chuỗi kia | 7 |
| Trigram | Cụm 3 ký tự liền nhau, dùng đo độ giống | 7 |
| Trọng số | Mức quan trọng của mỗi trường | 7 |
| Ngưỡng | Mức điểm để quyết định | 7 |
| Precision / Recall | Gợi ý đúng bao nhiêu % / tìm ra được bao nhiêu % | 7 |
| Human-in-the-loop | Con người quyết định ở bước cuối | 7 |
| Hash (SHA-256) | "Dấu vân tay" của nội dung | 8 |
| LLM / prompt / token (AI) | Mô hình ngôn ngữ lớn / nội dung gửi AI / đơn vị tính phí | 8 |
| Hallucination | AI bịa thông tin | 8 |
| PII | Thông tin định danh cá nhân | 8 |
| Crawler / Selenium | Chương trình tự lấy dữ liệu web / điều khiển trình duyệt thật | 9 |
| Idempotent (lũy đẳng) | Chạy lại nhiều lần cho cùng kết quả | 9 |
| Watermark | Mốc đã xử lý tới đâu | 9 |
| Thread | Luồng: một dòng việc chạy song song | 9 |
| Heartbeat | Nhịp tim: tín hiệu định kỳ báo "còn sống" | 9 |
| Null safety | Kotlin bắt xử lý giá trị có thể rỗng | 10 |
| Coroutine | Việc có thể tạm dừng để chờ mà không treo app | 10 |
| StateFlow / Channel | Hộp luôn có giá trị hiện tại / ống truyền tin một lần | 10 |
| Composable / Recomposition | Hàm vẽ giao diện / tự vẽ lại khi dữ liệu đổi | 10 |
| Clean Architecture | Chia tầng, phụ thuộc hướng vào lõi nghiệp vụ | 11 |
| Repository | Lớp che giấu nguồn dữ liệu | 11 |
| Use case | Một hành động nghiệp vụ kèm luật | 11 |
| DI | Nhận phụ thuộc từ bên ngoài | 11 |
| MVVM / MVI | Tách View–ViewModel / thêm luồng dữ liệu một chiều | 11 |
| State / Action / Effect | Trạng thái / thao tác gửi vào / sự kiện một lần | 11 |
| Docker image / container / volume | Khuôn / bản đang chạy / nơi lưu bền vững | 12 |
| Gunicorn / WSGI | Máy chủ ứng dụng Python / chuẩn giao tiếp | 12 |
| Reverse proxy | Máy chủ đứng trước chuyển tiếp request | 12 |
| Unit test / Integration test | Kiểm tra một phần / nhiều phần ghép lại | 12 |
| Fake | Đồ giả thay cho phần phụ thuộc khi test | 12 |

⬅️ [Bài 12](12_bao_mat_trien_khai_test.md) · 🏠 [Về Bài 0](00_doc_truoc.md)
