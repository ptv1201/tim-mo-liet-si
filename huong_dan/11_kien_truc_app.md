# Bài 11 – Kiến trúc app: Clean Architecture và MVVM/MVI

Mục tiêu: giải thích được **vì sao** code app được chia thành nhiều thư mục như vậy, và lần theo được một lần tìm kiếm từ lúc bấm nút đến lúc kết quả hiện lên.

Hội đồng **rất hay hỏi** phần này, vì "kiến trúc" là thứ phân biệt một app làm cẩn thận với một app làm cho chạy được.

---

## 11.1. Vì sao cần "kiến trúc"?

Hãy tưởng tượng một **nhà hàng không chia việc**: một người vừa nấu, vừa bưng, vừa thu tiền, vừa đi chợ. Chạy được, nhưng:
- muốn đổi chợ mua hàng thì người đó phải đổi cả cách nấu;
- muốn kiểm tra món ăn có ngon không thì phải mở cả nhà hàng ra;
- người đó nghỉ ốm thì cả nhà hàng đứng.

Code cũng vậy. Nếu nhét tất cả (vẽ giao diện, gọi mạng, đọc JSON, kiểm tra luật) vào một file thì rất khó sửa và khó kiểm thử. **Kiến trúc** là cách **chia việc** cho từng phần code.

---

## 11.2. Clean Architecture: ba tầng, phụ thuộc một chiều

Dự án chia app thành **3 tầng**, mỗi tầng một thư mục trong [android/app/src/main/java/vn/timmolietsi/app/](../android/app/src/main/java/vn/timmolietsi/app/):

```
┌──────────────────────────┐      ┌───────────────────────────────┐      ┌──────────────────────────┐
│ presentation/            │      │ domain/                       │      │ data/                    │
│ (giao diện)              │ ───► │ (lõi nghiệp vụ)               │ ◄─── │ (lấy dữ liệu)            │
│ - các màn hình Compose   │ dùng │ - model: Post, MartyrRecord…  │ làm  │ - HttpClient: gọi mạng   │
│ - các ViewModel          │      │ - interface Repository        │ theo │ - Mappers: JSON → model  │
│                          │      │ - UseCase: luật nghiệp vụ     │      │ - RepositoryImpl         │
└──────────────────────────┘      │ KOTLIN THUẦN, không Android   │      │ - SessionStore           │
                                  └───────────────────────────────┘      └──────────────────────────┘
                                   di/AppContainer.kt: nơi DUY NHẤT nối ba tầng với nhau
```

So với nhà hàng:

| Tầng | Nhà hàng | Làm gì | Không được làm gì |
|---|---|---|---|
| **presentation** | Người phục vụ | Hiện thông tin, nhận thao tác bấm | Không tự gọi mạng, không tự đọc JSON |
| **domain** | Đầu bếp trưởng + **công thức nấu** | Định nghĩa dữ liệu và **luật nghiệp vụ** | **Không biết gì về Android**, mạng hay giao diện |
| **data** | Người đi chợ | Lấy dữ liệu (gọi API), đổi JSON thành model | Không quyết định luật nghiệp vụ |

### Luật quan trọng nhất: **phụ thuộc chỉ hướng vào domain**
- `presentation` **dùng** domain.
- `data` **làm theo hợp đồng** của domain.
- `domain` **không biết** hai tầng kia tồn tại.

Vì sao? Domain là phần **quý nhất**: luật nghiệp vụ như "từ chối bài phải có lý do", "năm hy sinh không thể trước năm sinh". Giữ nó **độc lập** thì đổi giao diện hay đổi cách gọi mạng không ảnh hưởng tới luật.

---

## 11.3. Tầng domain: ba thứ

### (1) Model: dữ liệu ([Models.kt](../android/app/src/main/java/vn/timmolietsi/app/domain/model/Models.kt))
Các `data class` mô tả dữ liệu: `Post`, `MartyrRecord`, `SearchQuery`, `SearchPage`, `User`… Ví dụ:
```kotlin
data class SearchQuery(
    val text: String = "",
    val source: SourceFilter = SourceFilter.ALL,   // Tất cả / Chính thống / Người dùng
    val province: String = "",
    val providerRole: ProviderRole? = null,
)
```

### (2) Repository interface: bản hợp đồng ([Repositories.kt](../android/app/src/main/java/vn/timmolietsi/app/domain/repository/Repositories.kt))
```kotlin
interface SearchRepository {
    suspend fun search(query: SearchQuery, page: Int): SearchPage
    suspend fun record(id: Long): MartyrRecord
    suspend fun provinces(): List<Province>
}
```
Hợp đồng nói: "ai muốn làm kho dữ liệu tìm kiếm thì phải làm được 3 việc này". Nó **không nói** dữ liệu lấy từ mạng, từ CSDL trên máy hay từ đâu.

**Repository** (kho chứa) là một lớp trung gian **che giấu nguồn dữ liệu**. Màn hình chỉ nói "cho tôi kết quả tìm kiếm", không cần biết kết quả đến từ đâu.

### (3) Use case: luật nghiệp vụ ([UseCases.kt](../android/app/src/main/java/vn/timmolietsi/app/domain/usecase/UseCases.kt))
Mỗi use case là **một hành động** của người dùng, kèm luật kiểm tra:

| Use case | Luật |
|---|---|
| `LoginUseCase` | Email đúng dạng; có nhập mật khẩu |
| `RegisterUseCase` | Có tên; email đúng dạng; mật khẩu ≥ 8 ký tự; **phải đồng ý điều khoản** |
| `SavePostUseCase` | Có tiêu đề; có tên **hoặc** mô tả **hoặc** lời kể; bài cung cấp cần nghĩa trang hoặc lời kể; năm trong 1880–2030; **năm hy sinh không trước năm sinh** |
| `ReviewPostUseCase` | Từ chối bài **phải có lý do** |
| `DecideMatchUseCase` | Từ chối cặp khớp **phải có lý do** |
| `ManageUserUseCase` | Khoá tài khoản **phải có lý do** |
| `CheckAppVersionUseCase` | So phiên bản app với máy chủ: bắt buộc / nên / không cần cập nhật |

Ví dụ `SavePostUseCase.validate`:
```kotlin
val b = d.martyr.birthYear
val death = d.martyr.deathYear
if (b != null && death != null && death < b) throw ValidationException("Năm hy sinh không thể trước năm sinh.")
```

---

## 11.4. Tầng data: hiện thực hợp đồng

([RepositoriesImpl.kt](../android/app/src/main/java/vn/timmolietsi/app/data/repository/RepositoriesImpl.kt))
```kotlin
class SearchRepositoryImpl(private val http: HttpClient) : SearchRepository {   // "ký" hợp đồng SearchRepository
    override suspend fun search(query: SearchQuery, page: Int) = http.getJson(
        "search/", mapOf(
            "q" to query.text, "source" to query.source.code, "province" to query.province,
            "provider_role" to query.providerRole?.code, "page" to page,
        ),
    ).toSearchPage()
}
```
Đọc thành lời: "Gọi `GET /api/search/?q=…&source=…&page=…`, nhận JSON, đổi thành `SearchPage`."

- **`HttpClient`** ([HttpClient.kt](../android/app/src/main/java/vn/timmolietsi/app/data/remote/HttpClient.kt)): lo phần gọi mạng. Gắn token vào header; chờ tối đa 15 giây để kết nối, 30 giây để đọc; đổi mọi lỗi thành `DomainException` có câu tiếng Việt dễ hiểu (mất mạng, 401, 429…).
- **Mappers** ([Mappers.kt](../android/app/src/main/java/vn/timmolietsi/app/data/remote/Mappers.kt)): đổi JSON thành model. Ví dụ:
  ```kotlin
  fun JSONObject.toSearchPage(): SearchPage = SearchPage(
      items = optJSONArray("results").mapObjects { r ->
          if (r.str("type") == "record") SearchItem.RecordItem(r.getJSONObject("record").toRecord())
          else SearchItem.PostItem(r.getJSONObject("post").toPost())
      },
      nextPage = intOrNull("next"),
      ...
  )
  ```
  Mỗi kết quả có trường `type`: là `"record"` thì đổi thành `RecordItem`, ngược lại là `PostItem`.

Dự án **tự viết** tầng mạng bằng công cụ có sẵn của Android (`HttpURLConnection`, `org.json`), không dùng thư viện Retrofit. Ưu điểm: ít phụ thuộc bên ngoài, hiểu rõ HTTP. Nhược điểm: phải tự viết phần đổi JSON. App lớn hơn thì nên dùng Retrofit.

---

## 11.5. DI: ai tạo ra các đối tượng?

### Vấn đề
`SearchViewModel` cần `SearchUseCase`. `SearchUseCase` cần `SearchRepository`. `SearchRepositoryImpl` cần `HttpClient`. `HttpClient` cần `SessionStore`. Ai tạo ra chuỗi này?

### Dependency Injection (DI, "tiêm phụ thuộc")
Nguyên tắc: **một đối tượng không tự tạo thứ nó cần, mà nhận từ bên ngoài**. Giống đầu bếp không tự đi chợ, mà được giao nguyên liệu.

Dự án làm DI **thủ công** trong **một file duy nhất**, [AppContainer.kt](../android/app/src/main/java/vn/timmolietsi/app/di/AppContainer.kt):
```kotlin
class AppContainer(context: Context) {
    private val session = SessionStore(context.applicationContext)
    private val http = HttpClient(session)                                 // HttpClient nhận session
    val searchRepository: SearchRepository = SearchRepositoryImpl(http)     // Repository nhận http
    val search = SearchUseCase(searchRepository)                            // UseCase nhận repository
    ...
}
```
- `AppContainer` được tạo **một lần** khi app bật (trong `TimMoApp`).
- Màn hình lấy ViewModel qua hàm `appViewModel { … }` ([ViewModelFactory.kt](../android/app/src/main/java/vn/timmolietsi/app/presentation/common/ViewModelFactory.kt)):
  ```kotlin
  val vm = appViewModel { SearchViewModel(it.search, it.searchRepository, it.currentUser, ...) }
  ```
  `it` là `AppContainer`. ViewModel nhận đủ thứ nó cần từ container.

Lưu ý dòng `val searchRepository: SearchRepository = SearchRepositoryImpl(http)`: **kiểu** khai báo là **hợp đồng** (`SearchRepository`), còn **giá trị** là bản hiện thực. Cả app chỉ biết đến hợp đồng.

Nguyên lý đứng sau gọi là **Dependency Inversion** (đảo ngược phụ thuộc, chữ **D** trong bộ nguyên tắc thiết kế SOLID): phụ thuộc vào **hợp đồng**, không phụ thuộc vào **cài đặt cụ thể**.

Có các thư viện DI tự động như Hilt, Koin. Dự án dùng cách thủ công vì quy mô vừa phải, dễ hiểu, không có "phép màu" ẩn. Muốn đổi sang Hilt sau này chỉ cần sửa file này.

### Lợi ích lớn nhất: dễ kiểm thử
Khi kiểm thử, ta **thay** repository thật bằng **repository giả** ([Fakes.kt](../android/app/src/test/java/vn/timmolietsi/app/fakes/Fakes.kt)): không gọi mạng, trả về dữ liệu dựng sẵn. Use case và ViewModel **không biết** mình đang dùng đồ giả. Nhờ vậy test chạy trên máy tính trong vài giây, không cần máy chủ, không cần điện thoại.

---

## 11.6. MVVM: tách màn hình khỏi logic

**MVVM** = **M**odel – **V**iew – **V**iew**M**odel.
- **View**: màn hình Compose. Chỉ **vẽ** và **báo lại** khi người dùng bấm.
- **ViewModel**: "bộ não" của màn hình. **Giữ trạng thái** (đang tải? có lỗi? danh sách kết quả?) và **xử lý** thao tác (gọi use case).
- **Model**: dữ liệu và nghiệp vụ (tầng domain).

Lợi ích đặc biệt trên Android: khi **xoay ngang điện thoại**, Android **vẽ lại** màn hình từ đầu. Nếu dữ liệu nằm trong màn hình thì mất hết, phải tải lại. ViewModel **sống qua** lần xoay đó, nên dữ liệu vẫn còn.

---

## 11.7. MVI: thêm "luồng một chiều"

**MVI** = **M**odel – **V**iew – **I**ntent. Nó thêm **kỷ luật** cho MVVM: dữ liệu **chỉ chảy theo một vòng**:

```
          ┌─────────────── ② State (trạng thái mới) ───────────────┐
          │                                                         │
          ▼                                                         │
   ┌─────────────┐   ① Action ("người dùng vừa bấm Tìm")   ┌────────┴──────┐
   │    View     │ ───────────────────────────────────────► │   ViewModel   │
   │ (Compose)   │ ◄─────────────────────────────────────── │               │
   └─────────────┘   ③ Effect (sự kiện một lần:              └───────────────┘
                        "chuyển về màn hình đăng nhập")
```
Ba khái niệm:
1. **State** (trạng thái): **toàn bộ** những gì màn hình cần để vẽ, gom trong **một** `data class` **bất biến**. Muốn đổi thì tạo bản mới bằng `copy()`.
2. **Action** (hành động, còn gọi là Intent): những việc người dùng làm (gõ chữ, bấm tìm, chọn lọc, cuộn xuống cuối). View **chỉ có một cách** báo cho ViewModel: gọi `onAction(...)`.
3. **Effect** (hiệu ứng): sự kiện **xảy ra một lần** như chuyển màn hình, hiện thông báo ngắn. Effect không nằm trong State: nếu nằm trong State, mỗi lần xoay màn hình nó sẽ bị chạy lại.

### Lớp nền dùng chung ([MviViewModel.kt](../android/app/src/main/java/vn/timmolietsi/app/presentation/common/MviViewModel.kt))
```kotlin
abstract class MviViewModel<S, A, E>(initial: S) : ViewModel() {
    private val _state = MutableStateFlow(initial)
    val state: StateFlow<S> = _state.asStateFlow()           // ② màn hình đọc state (chỉ đọc)

    private val _effects = Channel<E>(Channel.BUFFERED)
    val effects = _effects.receiveAsFlow()                    // ③ ống truyền sự kiện một lần

    abstract fun onAction(action: A)                          // ① cửa duy nhất nhận thao tác

    protected fun setState(reduce: S.() -> S) = _state.update(reduce)   // tạo state mới từ state cũ
    protected fun emit(effect: E) { viewModelScope.launch { _effects.send(effect) } }

    protected fun launch(onError: (DomainException) -> Unit = {}, block: suspend () -> Unit) =
        viewModelScope.launch {
            try { block() }
            catch (e: DomainException) { onError(e) }          // lỗi nghiệp vụ → báo cho màn hình
            ...
        }
}
```
- `<S, A, E>` là ba "chỗ trống" (gọi là generic). Mỗi màn hình điền kiểu State, Action, Effect của riêng nó.
- `_state` có gạch dưới là **riêng tư**, chỉ ViewModel được sửa. Bên ngoài chỉ thấy `state`, **chỉ đọc**. Nhờ vậy **không ai khác** sửa được trạng thái.
- `launch(...)` chạy việc chờ (gọi mạng) và **bắt lỗi ở một chỗ duy nhất**, nên các ViewModel không phải tự viết try/catch.

Mỗi màn hình có một ViewModel kế thừa lớp này: `AuthViewModel`, `SearchViewModel`, `EditPostViewModel`, `PostDetailViewModel`, `ModerationViewModel`…

---

## 11.8. Lần theo một lần tìm kiếm, từ đầu đến cuối

Màn hình tìm kiếm có 3 thứ ([SearchViewModel.kt](../android/app/src/main/java/vn/timmolietsi/app/presentation/search/SearchViewModel.kt)):
```kotlin
data class SearchState(
    val query: SearchQuery = SearchQuery(),
    val items: List<SearchItem> = emptyList(),
    val nextPage: Int? = null,
    val loading: Boolean = false,
    val error: String? = null,
    val unread: Int = 0,                       // số thông báo chưa đọc
    val systemRole: SystemRole = SystemRole.USER,
    ...
)
sealed interface SearchAction {
    data class Text(val v: String) : SearchAction     // gõ chữ
    data object Submit : SearchAction                  // bấm tìm
    data class Source(val v: SourceFilter) : SearchAction   // chọn nguồn
    data object LoadMore : SearchAction                // cuộn gần hết
    ...
}
sealed interface SearchEffect { data object SessionExpired : SearchEffect }
```

Bà Lan gõ "nguyen van an" rồi bấm tìm trên bàn phím.

**① Gõ chữ.** Mỗi chữ gõ vào, ô nhập gọi `vm.onAction(SearchAction.Text("nguyen van an"))`. ViewModel:
```kotlin
is SearchAction.Text -> setState { copy(query = query.copy(text = action.v)) }
```
State mới có chữ mới, nên ô nhập vẽ lại và hiện đúng chữ.

**② Bấm tìm.** `vm.onAction(SearchAction.Submit)` → ViewModel gọi `load(reset = true)`:
```kotlin
private fun load(reset: Boolean) {
    val page = if (reset) 1 else currentState.nextPage ?: return
    setState { copy(loading = true, error = null) }           // (a) bật trạng thái "đang tải"
    launch(onError = ::handle) {
        val res = search(currentState.query, page)            // (b) gọi SearchUseCase
        setState { copy(items = if (reset) res.items else items + res.items,   // (c) cập nhật kết quả
                        nextPage = res.nextPage, loading = false, ...) }
    }
}
```
- (a) Màn hình thấy `loading = true` và hiện "Đang tải…".
- (b) `SearchUseCase` bỏ dấu cách thừa ở hai đầu chữ, rồi gọi `SearchRepository.search(...)`.

**③ Tầng data.** `SearchRepositoryImpl` gọi `HttpClient.getJson("search/", {q: "nguyen van an", source: "all", page: 1})`. Trên luồng I/O, app gửi:
```
GET /api/search/?q=nguyen+van+an&source=all&page=1
Authorization: Token 9f2c4a…
```

**④ Máy chủ** (Bài 4, 6): bỏ dấu từ khoá, lọc `search_text`, ghép bài đăng và bản ghi, trả về JSON.

**⑤ Đổi JSON thành model.** `toSearchPage()` cho ra `SearchPage(items = [RecordItem(...), ...], nextPage = 2, ...)`.

**⑥ Cập nhật state.** (c) `setState { copy(items = ..., loading = false) }`.

**⑦ Vẽ lại.** Màn hình đang theo dõi state:
```kotlin
val s by vm.state.collectAsStateWithLifecycle()
```
State đổi nên Compose vẽ lại: `LazyColumn` hiện các `RecordCard`, `PostCard`; chữ "Đang tải…" biến mất.

**⑧ Nếu token hết hạn.** Máy chủ trả 401 → `HttpClient` ném `DomainException(UNAUTHORIZED)` → `launch` bắt lỗi, gọi `handle`:
```kotlin
private fun handle(e: DomainException) {
    setState { copy(loading = false, error = e.message) }            // hiện lỗi trên màn hình
    if (e.kind == DomainException.Kind.UNAUTHORIZED) emit(SearchEffect.SessionExpired)   // sự kiện một lần
}
```
Màn hình nhận Effect và chuyển về trang đăng nhập:
```kotlin
CollectEffects(vm.effects) { if (it == SearchEffect.SessionExpired) onSessionExpired() }
```

**Thêm: tự làm mới.** Mỗi lần màn hình hiện lại (`ON_RESUME`), Action `Start` làm mới số thông báo và số việc chờ duyệt. Nếu lần tải cuối đã **quá 60 giây** thì tự tải lại danh sách, để người dùng luôn thấy dữ liệu mới mà không phải làm gì.

---

## 11.9. Kiểm tra lại hai lần: app **và** máy chủ

Luật "từ chối phải có lý do" có ở **cả** `ReviewPostUseCase` (app) **lẫn** `ModPostViewSet.review` (máy chủ). Không phải làm thừa:
- **App kiểm tra** để báo lỗi **ngay**, không phải chờ mạng: trải nghiệm tốt hơn.
- **Máy chủ kiểm tra** để **an toàn**: ai đó có thể gọi thẳng API mà không qua app.

---

## 11.10. Cập nhật app sau khi phát hành ([AppGate.kt](../android/app/src/main/java/vn/timmolietsi/app/presentation/app/AppGate.kt))

Mỗi lần mở, app hỏi `GET /api/app-config/`. Máy chủ trả về:
- `min_version_code`: phiên bản **tối thiểu**;
- `latest_version_code`: phiên bản **mới nhất**;
- `post_tips`: lời khuyên đăng bài;
- `announcement`: thông báo chung.

`CheckAppVersionUseCase` so sánh:
```kotlin
currentVersionCode < config.minVersionCode    -> UpdateNeed.REQUIRED   // bắt buộc cập nhật: chặn dùng, có nút mở Play Store
currentVersionCode < config.latestVersionCode -> UpdateNeed.OPTIONAL   // nhắc nhẹ
else                                          -> UpdateNeed.NONE
```
Nhờ vậy quản trị viên **sửa lời khuyên, thông báo, ép cập nhật mà không cần phát hành bản app mới**. Mất mạng thì dùng giá trị mặc định, không chặn người dùng.

---

## Tự kiểm tra

1. Ba tầng là gì? Tầng nào không được biết gì về Android?
2. "Phụ thuộc hướng vào domain" nghĩa là gì? Lợi ích?
3. Repository là gì? Interface và bản hiện thực khác nhau thế nào?
4. DI là gì? Dự án làm DI ở file nào?
5. State, Action, Effect khác nhau thế nào? Vì sao "chuyển về đăng nhập" là Effect, không phải State?
6. Kể lại 8 bước của một lần tìm kiếm.
7. Vì sao luật kiểm tra có ở cả app và máy chủ?

<details>
<summary>Đáp án</summary>

1. presentation (giao diện), domain (lõi nghiệp vụ), data (lấy dữ liệu). Domain không biết gì về Android.
2. presentation và data đều dựa vào domain; domain không dựa vào ai. Đổi giao diện hay cách gọi mạng thì không phải sửa luật nghiệp vụ, và test được domain bằng Kotlin thuần.
3. Lớp trung gian che giấu nguồn dữ liệu. Interface là hợp đồng (phải làm được gì). Bản hiện thực (`…Impl`) là cách làm cụ thể (gọi API).
4. Đối tượng nhận thứ nó cần từ bên ngoài thay vì tự tạo. File `di/AppContainer.kt`.
5. State: toàn bộ dữ liệu để vẽ màn hình. Action: thao tác người dùng gửi vào. Effect: sự kiện xảy ra một lần. Nếu để trong State, mỗi lần xoay màn hình sự kiện sẽ chạy lại.
6. Gõ chữ (Action Text) → bấm tìm (Submit) → bật loading, gọi use case → repository gọi API → máy chủ tìm, trả JSON → đổi JSON thành model → cập nhật state → Compose vẽ lại (hoặc 401 → Effect SessionExpired).
7. App: báo lỗi nhanh. Máy chủ: an toàn, vì app có thể bị bỏ qua hoặc bị sửa.
</details>

## Nói khi bảo vệ

> "App theo Clean Architecture với ba tầng: domain chứa model, interface repository và use case, viết bằng Kotlin thuần, không phụ thuộc Android; data hiện thực các interface bằng cách gọi REST API; presentation là các màn hình Compose và ViewModel. Phụ thuộc chỉ hướng vào domain, các tầng được nối với nhau bằng dependency injection thủ công trong AppContainer. Mỗi màn hình theo MVI: View gửi Action vào ViewModel, ViewModel cập nhật một State bất biến, sự kiện một lần như điều hướng đi qua Effect. Nhờ tách tầng, em kiểm thử use case và ViewModel bằng repository giả, chạy JUnit thuần, không cần máy ảo."

⬅️ [Bài 10](10_kotlin_android.md) · ➡️ [Bài 12 – Bảo mật, triển khai, kiểm thử](12_bao_mat_trien_khai_test.md)
