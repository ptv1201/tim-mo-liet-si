# Bài 10 – Kotlin và Android cơ bản

Mục tiêu: đọc được code Kotlin trong `android/`, biết một app Android gồm những phần gì, và hiểu giao diện được vẽ bằng Jetpack Compose thế nào.

---

## Phần A – Kotlin vừa đủ để đọc code

**Kotlin** là ngôn ngữ Google khuyên dùng để viết app Android. Mỗi mục dưới đây có ví dụ, kèm chỗ dùng trong dự án.

### A1. `val` và `var`
```kotlin
val ten = "An"      // val = giá trị CỐ ĐỊNH, không gán lại được
var dem = 0         // var = biến, gán lại được
dem = 1             // OK
ten = "Bình"        // LỖI: val không gán lại được
```
Dự án dùng `val` gần như mọi nơi. Dữ liệu không đổi thì ít lỗi bất ngờ hơn.

### A2. An toàn với "rỗng" (null safety)
Lỗi hay gặp nhất khi lập trình là dùng một thứ **không tồn tại** (null), làm app bị văng (crash). Kotlin bắt ghi rõ thứ gì **có thể rỗng**, bằng dấu `?`:
```kotlin
val namSinh: Int = 1950      // chắc chắn có
val namMat: Int? = null      // CÓ THỂ không có (người dùng không nhớ)

namMat + 1                   // LỖI biên dịch: có thể là null
namMat?.plus(1)              // "?." = nếu khác null thì làm, null thì thôi
namMat ?: 0                  // "?:" = nếu null thì dùng 0 (gọi là toán tử Elvis)
```
Ví dụ trong dự án ([SessionStore.kt](../android/app/src/main/java/vn/timmolietsi/app/data/local/SessionStore.kt)):
```kotlin
var token: String?           // chưa đăng nhập thì không có token → null
```

### A3. Hàm
```kotlin
fun cong(a: Int, b: Int): Int {   // nhận hai số nguyên, trả một số nguyên
    return a + b
}
fun cong2(a: Int, b: Int) = a + b // viết gọn một dòng
```

### A4. `data class`: lớp để chứa dữ liệu
```kotlin
data class Province(val code: String, val name: String)

val p = Province("ha-noi", "Hà Nội")
val p2 = p.copy(name = "Thủ đô")   // copy(): tạo BẢN SAO, đổi vài trường, bản gốc giữ nguyên
```
Dự án dùng `data class` cho mọi dữ liệu: `Post`, `MartyrRecord`, `SearchQuery`, và các **State** của màn hình (Bài 11). Hàm `copy()` dùng **rất nhiều**, vì dự án không sửa dữ liệu cũ mà tạo bản mới.

### A5. `enum class`: tập giá trị cố định
```kotlin
enum class PostKind(val code: String, val label: String) {
    SEEKING("seeking", "Thân nhân tìm mộ"),
    PROVIDING("providing", "Cung cấp thông tin mộ"),
}
```
Biến kiểu `PostKind` chỉ nhận được một trong hai giá trị trên, không gõ nhầm được.

### A6. `sealed interface`: "một trong các loại sau, không có loại khác"
```kotlin
sealed interface SearchItem {
    data class PostItem(val post: Post) : SearchItem          // hoặc là bài đăng
    data class RecordItem(val record: MartyrRecord) : SearchItem   // hoặc là bản ghi
}
```
Khi xử lý bằng `when`, Kotlin **kiểm tra bạn đã xét đủ mọi loại chưa**. Quên một loại thì không biên dịch được:
```kotlin
when (item) {
    is SearchItem.PostItem -> PostCard(item.post)
    is SearchItem.RecordItem -> RecordCard(item.record)
}
```
Dự án dùng kiểu này cho kết quả tìm kiếm, và cho mọi **Action**, **Effect** của màn hình (Bài 11).

### A7. Lambda: hàm không tên
```kotlin
val gapDoi = { x: Int -> x * 2 }   // một hàm nhỏ: nhận x, trả x*2
gapDoi(5)                          // → 10
listOf(1, 2, 3).map { it * 2 }     // "it" = phần tử đang xét → [2, 4, 6]
```
Trong giao diện, lambda dùng cho **việc cần làm khi bấm**: `Button(onClick = { … })`.

### A8. Extension function: thêm hàm cho lớp có sẵn
```kotlin
fun JSONObject.toPost() = Post(...)   // thêm hàm toPost() cho lớp JSONObject của Android
val post = json.toPost()              // gọi như thể JSONObject vốn có hàm này
```
File [Mappers.kt](../android/app/src/main/java/vn/timmolietsi/app/data/remote/Mappers.kt) toàn những hàm kiểu này: `toPost`, `toRecord`, `toSearchPage`…

### A9. `operator fun invoke`: gọi đối tượng như gọi hàm
```kotlin
class LoginUseCase(...) {
    suspend operator fun invoke(email: String, password: String) { ... }
}
val login = LoginUseCase(repo)
login("a@x.vn", "matkhau")    // gọi như hàm, thay vì login.invoke(...)
```

### A10. `interface`: bản hợp đồng
**Interface** chỉ liệt kê **những việc phải làm được**, không nói **làm thế nào**:
```kotlin
interface SearchRepository {
    suspend fun search(query: SearchQuery, page: Int): SearchPage
}
```
Một lớp khác **ký hợp đồng** bằng cách hiện thực đủ các hàm đó:
```kotlin
class SearchRepositoryImpl(...) : SearchRepository {
    override suspend fun search(...) = http.getJson("search/", ...).toSearchPage()
}
```
Bài 11 giải thích vì sao tách hợp đồng và cách làm như vậy lại quan trọng.

---

## Phần B – Làm việc "chờ" mà không treo app: coroutine

### Vấn đề
Gọi mạng mất khoảng 0,5–3 giây. App Android có một **luồng chính** (main thread) lo vẽ giao diện và nhận thao tác bấm. Nếu bắt luồng chính **đứng chờ mạng**, app **đơ cứng**; quá 5 giây Android còn hiện hộp thoại "Ứng dụng không phản hồi".

### Coroutine: "việc có thể tạm dừng"
Ví dụ đời thường: bạn đặt nồi cơm (việc lâu), **trong lúc chờ** thì đi rửa rau, cơm chín thì quay lại. Bạn không đứng nhìn nồi cơm.

Kotlin có **coroutine** làm đúng như vậy:
```kotlin
suspend fun get(path: String): String = withContext(Dispatchers.IO) {   // chuyển sang luồng chuyên làm việc mạng
    ... mở kết nối, chờ dữ liệu ...
}
```
- `suspend` đánh dấu hàm **có thể tạm dừng** để chờ (chờ mạng). Chỉ gọi được từ trong một coroutine.
- `withContext(Dispatchers.IO)`: làm phần này trên **luồng I/O** (luồng dành cho mạng, đọc file), không phải luồng chính.
- `viewModelScope.launch { … }`: **bắt đầu** một coroutine gắn với màn hình. Rời khỏi màn hình thì coroutine **tự huỷ**, không chạy thừa, không tốn pin.

Điểm hay: code viết **từ trên xuống như bình thường**, không phải lồng nhiều tầng hàm gọi lại:
```kotlin
launch {
    val me = currentUser()                 // chờ mạng (không treo app)
    val unread = notifications.unreadCount()   // chờ tiếp
    setState { copy(unread = unread) }     // cập nhật giao diện
}
```

### StateFlow và Channel: "đường ống" dữ liệu
- **StateFlow**: một chiếc hộp **luôn chứa một giá trị hiện tại**, và **báo cho người theo dõi** mỗi khi giá trị đổi. Giống bảng điểm trên sân bóng: luôn hiện tỉ số, đổi là mọi người thấy ngay. Màn hình theo dõi StateFlow để tự vẽ lại.
- **Channel**: một **ống truyền tin một lần**. Mỗi tin chỉ được nhận **một lần**. Dùng cho sự kiện như "chuyển sang màn hình khác", "hiện thông báo ngắn".

---

## Phần C – Một app Android gồm những gì

| Thành phần | Là gì | Trong dự án |
|---|---|---|
| **Gradle** | Công cụ "đóng gói": tải thư viện, biên dịch, tạo file cài đặt APK | [build.gradle.kts](../android/app/build.gradle.kts), [libs.versions.toml](../android/gradle/libs.versions.toml) (danh sách thư viện và phiên bản) |
| **AndroidManifest.xml** | "Giấy khai sinh" của app: tên, biểu tượng, quyền cần xin, màn hình khởi động | [AndroidManifest.xml](../android/app/src/main/AndroidManifest.xml) |
| **Application** | Đối tượng tạo **một lần** khi app bật, sống suốt thời gian app chạy | [TimMoApp.kt](../android/app/src/main/java/vn/timmolietsi/app/TimMoApp.kt): tạo `AppContainer` |
| **Activity** | Một "cửa sổ" của app | [MainActivity.kt](../android/app/src/main/java/vn/timmolietsi/app/MainActivity.kt): app chỉ có **một** Activity, các màn hình con do Compose chuyển qua lại |
| **SharedPreferences** | Kho nhỏ kiểu khoá–giá trị, chỉ app này đọc được | Lưu token và địa chỉ máy chủ |

### Một số cài đặt đáng chú ý trong build.gradle.kts
```kotlin
minSdk = 26          // chạy trên Android 8.0 trở lên
targetSdk = 36
versionCode = 1      // số phiên bản, dùng để so khi kiểm tra cập nhật (Bài 11)
versionName = "0.1.0"
buildConfigField("String", "API_BASE_URL", "\"http://127.0.0.1:8000/api/\"")      // bản thử
// release: "https://timmolietsi.vn/api/"                                          // bản chính thức
```
`BuildConfig.API_BASE_URL` là hằng số được "đóng" vào app lúc build. Bản thử gọi máy tính của bạn, bản chính thức gọi máy chủ thật qua HTTPS.

### Trong AndroidManifest.xml
- `uses-permission INTERNET`: xin quyền dùng mạng.
- `android:name=".TimMoApp"`: dùng lớp Application của dự án.
- `allowBackup="false"`: **không** sao lưu dữ liệu app lên đám mây Google, để token không bị chép đi nơi khác.
- `networkSecurityConfig`: quy định được gọi HTTP thường tới đâu. Bản chính thức chỉ cho HTTPS.

### Chạy thử: `adb reverse`
Điện thoại hoặc máy ảo và máy tính là **hai máy khác nhau**. Trên điện thoại, `127.0.0.1` là chính điện thoại, không phải máy tính. Lệnh `adb reverse tcp:8000 tcp:8000` **nối cổng 8000** của điện thoại về cổng 8000 của máy tính, nơi backend đang chạy.

---

## Phần D – Jetpack Compose: vẽ giao diện bằng code

### Cách cũ và cách mới
- **Cách cũ** (XML): vẽ khung giao diện trong file XML, rồi viết code **ra lệnh sửa** từng phần: "ô này đổi chữ", "nút kia ẩn đi". Giống tự tay bật tắt từng bóng đèn. Dễ quên, dễ lệch.
- **Compose** (cách mới, dự án dùng): viết hàm **mô tả giao diện trông thế nào ứng với dữ liệu hiện tại**. Dữ liệu đổi thì Compose **tự vẽ lại** phần liên quan. Việc tự vẽ lại này gọi là **recomposition**. Giống hệ thống đèn tự động: chỉ cần nói "phòng có người thì sáng".

### Hàm `@Composable`
```kotlin
@Composable
fun RecordCard(r: MartyrRecord, onClick: () -> Unit) {
    Card(Modifier.fillMaxWidth().padding(12.dp).clickable(onClick = onClick)) {
        Column {
            Text(if (r.isOfficial) "Nguồn chính thống" else "Nguồn cộng đồng")
            Text("Liệt sĩ ${r.fullName}")
            if (r.cemetery.isNotBlank()) Text("An táng: ${r.cemetery}")
        }
    }
}
```
Đọc thành lời ([SearchScreen.kt](../android/app/src/main/java/vn/timmolietsi/app/presentation/search/SearchScreen.kt)): "Một thẻ rộng hết màn hình, cách lề 12dp, bấm được. Bên trong là một cột gồm: dòng ghi loại nguồn, dòng 'Liệt sĩ + họ tên', và **nếu có** nghĩa trang thì thêm dòng 'An táng: …'."

Các khối hay gặp:

| Khối | Làm gì |
|---|---|
| `Column` / `Row` / `Box` | Xếp các thứ bên trong theo cột dọc / hàng ngang / chồng lên nhau |
| `Text` | Chữ |
| `OutlinedTextField` | Ô nhập chữ |
| `Button`, `TextButton` | Nút bấm |
| `Card` | Thẻ có viền, nền |
| `LazyColumn` | Danh sách dài cuộn được. **Chỉ vẽ phần đang hiện trên màn hình**, nên có hàng nghìn dòng vẫn mượt |
| `Scaffold` | Khung màn hình: thanh tiêu đề trên cùng, nút nổi ("+ Đăng bài"), phần nội dung |
| `FilterChip` | Nút chọn lọc (Chính thống / Người dùng / Tất cả) |
| `Modifier` | Chỉnh kích thước, khoảng cách, xử lý bấm… nối liền bằng dấu chấm |
| `dp` | Đơn vị kích thước, tự co giãn theo màn hình |

### Chạy việc khi màn hình hiện lên
```kotlin
LifecycleEventEffect(Lifecycle.Event.ON_RESUME) {   // mỗi lần màn hình hiện lại (mở app, quay lại từ nền)
    vm.onAction(SearchAction.Start)                  // làm mới số thông báo, việc chờ duyệt…
}
```
Và **cuộn vô hạn**:
```kotlin
itemsIndexed(s.items) { i, item ->
    if (i >= s.items.size - 5) LaunchedEffect(s.items.size) { vm.onAction(SearchAction.LoadMore) }
    ...
}
```
Đọc thành lời: "Khi vẽ tới mục **còn cách cuối 5 mục**, xin tải trang tiếp." Người dùng cuộn mãi không phải bấm "trang sau".

### Chuyển màn hình: Navigation Compose
File [AppNavigation.kt](../android/app/src/main/java/vn/timmolietsi/app/presentation/navigation/AppNavigation.kt). Mỗi màn hình có một **địa chỉ** (route), giống URL của web:
```kotlin
object Routes {
    const val HOME = "home"
    const val POST = "post/{id}"            // {id} là chỗ điền số bài
    const val MODERATION = "moderation"
    fun post(id: Long) = "post/$id"
}
NavHost(nav, startDestination = Routes.HOME) {
    composable(Routes.HOME) { SearchScreen(openPost = { nav.navigate(Routes.post(it)) }, ...) }
    composable(Routes.POST, idArg) { PostDetailScreen(id, back = { nav.popBackStack() }, ...) }
}
```
- `nav.navigate("post/12")`: **mở** màn hình bài 12, chồng lên màn hình hiện tại.
- `nav.popBackStack()`: **quay lại** màn hình trước.
- Chưa đăng nhập (`loggedIn == false`) thì hiện màn hình đăng nhập thay cho mọi màn hình khác.

### Giao diện sáng / tối
`AppTheme` trong `MainActivity.kt` chọn bảng màu sáng hoặc tối theo cài đặt của điện thoại (`isSystemInDarkTheme()`). Màu chủ đạo là đỏ trầm `#8B1E1E`. Các thành phần lấy từ **Material 3**, bộ thiết kế chuẩn của Google.

---

## Tự kiểm tra

1. `val` và `var` khác nhau thế nào?
2. `String?` nghĩa là gì? `x ?: 0` nghĩa là gì?
3. `data class` có hàm `copy()` dùng để làm gì?
4. Vì sao không được chờ mạng trên luồng chính?
5. Compose khác cách làm giao diện cũ ở điểm nào?
6. `LazyColumn` khác `Column` ở điểm nào?
7. Vì sao chạy thử cần `adb reverse`?

<details>
<summary>Đáp án</summary>

1. `val` không gán lại được, `var` gán lại được.
2. Chuỗi có thể rỗng (null). `x ?: 0` nghĩa là nếu x là null thì dùng 0.
3. Tạo bản sao, đổi vài trường, bản gốc giữ nguyên.
4. Luồng chính lo vẽ giao diện. Chờ mạng ở đó làm app đơ, quá lâu thì Android báo "không phản hồi".
5. Compose mô tả giao diện theo dữ liệu, dữ liệu đổi thì tự vẽ lại. Cách cũ phải ra lệnh sửa từng phần.
6. `LazyColumn` chỉ vẽ các mục đang hiện trên màn hình, phù hợp danh sách dài. `Column` vẽ tất cả.
7. Trên điện thoại, 127.0.0.1 là chính điện thoại. `adb reverse` nối cổng 8000 của điện thoại về máy tính đang chạy backend.
</details>

## Nói khi bảo vệ

> "App viết bằng Kotlin, giao diện dùng Jetpack Compose theo kiểu khai báo: em mô tả giao diện ứng với trạng thái, trạng thái đổi thì Compose tự vẽ lại. Gọi mạng dùng coroutine trên luồng I/O nên giao diện không bị treo. App chỉ có một Activity, chuyển màn hình bằng Navigation Compose. Trên máy chỉ lưu token và địa chỉ máy chủ trong SharedPreferences; app tắt sao lưu đám mây, và bản phát hành chỉ cho phép HTTPS."

⬅️ [Bài 9](09_nhap_du_lieu_va_quet.md) · ➡️ [Bài 11 – Kiến trúc app](11_kien_truc_app.md)
