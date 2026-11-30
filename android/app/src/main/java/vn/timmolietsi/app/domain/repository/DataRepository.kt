package vn.timmolietsi.app.domain.repository

import vn.timmolietsi.app.domain.model.DataJob
import vn.timmolietsi.app.domain.model.ExcelPreview

/** Quản trị viên cập nhật dữ liệu nguồn: cào lại website, nhập file Excel đã sưu tầm. */
interface DataRepository {
    suspend fun status(): DataJob
    /** kind = "nguoiduado" | "chinhsachquandoi" */
    suspend fun crawl(kind: String): DataJob
    suspend fun cancel(): DataJob
    suspend fun previewExcel(bytes: ByteArray, fileName: String, source: String): ExcelPreview
    suspend fun importExcel(bytes: ByteArray, fileName: String, source: String): DataJob
}
