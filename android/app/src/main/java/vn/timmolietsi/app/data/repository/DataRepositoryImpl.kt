package vn.timmolietsi.app.data.repository

import org.json.JSONArray
import org.json.JSONObject
import vn.timmolietsi.app.data.remote.HttpClient
import vn.timmolietsi.app.data.remote.mapObjects
import vn.timmolietsi.app.domain.model.DataJob
import vn.timmolietsi.app.domain.model.DataSource
import vn.timmolietsi.app.domain.model.ExcelPreview
import vn.timmolietsi.app.domain.repository.DataRepository

class DataRepositoryImpl(private val http: HttpClient) : DataRepository {
    override suspend fun status() = http.getJson("mod/data-jobs/").toDataJob()
    override suspend fun crawl(kind: String) = JSONObject(http.post("mod/data-jobs/", JSONObject().put("kind", kind))).toDataJob()
    override suspend fun cancel() = JSONObject(http.post("mod/data-jobs/", JSONObject().put("action", "cancel"))).toDataJob()

    override suspend fun previewExcel(bytes: ByteArray, fileName: String, source: String) = JSONObject(
        http.uploadForm("mod/import/", mapOf("source" to source, "dry_run" to "1"), "file", bytes, mimeOf(fileName), fileName),
    ).toExcelPreview()

    override suspend fun importExcel(bytes: ByteArray, fileName: String, source: String) = JSONObject(
        http.uploadForm("mod/import/", mapOf("source" to source, "dry_run" to "0"), "file", bytes, mimeOf(fileName), fileName),
    ).toDataJob()

    private fun mimeOf(name: String) = when {
        name.endsWith(".csv", true) -> "text/csv"
        else -> "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    }
}

private fun JSONArray?.strs(): List<String> =
    if (this == null) emptyList() else (0 until length()).map { optString(it) }.filter { it.isNotBlank() }

private fun JSONObject.s(k: String) = if (!has(k) || isNull(k)) "" else optString(k)

internal fun JSONObject.toDataJob(): DataJob {
    val result = optJSONObject("result") ?: JSONObject()
    return DataJob(
        state = s("state").ifBlank { "idle" }, kind = s("kind"), kindLabel = s("kind_label"), by = s("by"),
        startedAt = s("started_display"), finishedAt = s("finished_display"), progress = s("progress"),
        log = optJSONArray("log").strs(), error = s("error"),
        summary = listOf(result.s("crawl"), result.s("summary")).filter { it.isNotBlank() }.joinToString("\n"),
        newRecords = result.optInt("new_records"), cancelRequested = optBoolean("cancel_requested"),
        sources = optJSONArray("sources").mapObjects {
            DataSource(it.s("kind"), it.s("label"), it.s("note"), it.optInt("records"), it.s("last_update"))
        },
    )
}

internal fun JSONObject.toExcelPreview(): ExcelPreview {
    val mapping = optJSONObject("mapping") ?: JSONObject()
    val skipped = optJSONObject("skipped") ?: JSONObject()
    return ExcelPreview(
        sheet = s("sheet"), headerRow = optInt("header_row"),
        mapping = mapping.keys().asSequence().map { "${mapping.optString(it)} → $it" }.toList(),
        unmapped = optJSONArray("unmapped").strs(), rowsOk = optInt("rows_ok"), rowsTotal = optInt("rows_total"),
        nameless = optInt("nameless"), skipped = skipped.keys().asSequence().map { "$it: ${skipped.optInt(it)}" }.toList(),
        warnings = optJSONArray("warnings").strs(),
        sampleRows = optJSONArray("preview").mapObjects { r ->
            listOf(r.s("full_name"), r.s("birth_year").let { if (it.isNotBlank()) "SN $it" else "" },
                r.s("death_year").let { if (it.isNotBlank()) "HS $it" else "" }, r.s("hometown"), r.s("cemetery"))
                .filter { it.isNotBlank() }.joinToString(" · ")
        },
    )
}
