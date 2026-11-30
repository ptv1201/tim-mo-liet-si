package vn.timmolietsi.app.domain.model

/** Một nguồn dữ liệu cào được (nguoiduado, chinhsachquandoi) và tình trạng trong CSDL. */
data class DataSource(
    val kind: String,
    val label: String,
    val note: String,
    val records: Int,
    val lastUpdate: String,
)

/** Tác vụ cập nhật dữ liệu nguồn (cào lại hoặc nhập file Excel), chạy nền trên máy chủ. */
data class DataJob(
    val state: String = "idle",          // idle | running | done | failed | cancelled
    val kind: String = "",
    val kindLabel: String = "",
    val by: String = "",
    val startedAt: String = "",
    val finishedAt: String = "",
    val progress: String = "",
    val log: List<String> = emptyList(),
    val error: String = "",
    val summary: String = "",
    val newRecords: Int = 0,
    val cancelRequested: Boolean = false,
    val sources: List<DataSource> = emptyList(),
) {
    val isRunning get() = state == "running"
}

/** Kết quả đọc thử file Excel/CSV: máy nhận ra cột nào, bao nhiêu dòng hợp lệ, cảnh báo theo số dòng. */
data class ExcelPreview(
    val sheet: String,
    val headerRow: Int,
    val mapping: List<String>,
    val unmapped: List<String>,
    val rowsOk: Int,
    val rowsTotal: Int,
    val nameless: Int,
    val skipped: List<String>,
    val warnings: List<String>,
    val sampleRows: List<String>,
)
