package com.agrismart.app

import android.content.ClipData
import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.os.CancellationSignal
import android.os.ParcelFileDescriptor
import android.print.PageRange
import android.print.PrintAttributes
import android.print.PrintDocumentAdapter
import android.print.PrintDocumentInfo
import android.print.PrintManager
import androidx.core.content.FileProvider
import java.io.File
import java.io.FileOutputStream

internal object FinancialDocumentActions {

    private fun validate(context: Context, file: File) {
        val directory = File(
            context.cacheDir, "financial_documents"
        ).canonicalFile

        require(file.canonicalFile.parentFile == directory)
        require(file.isFile && file.extension == "pdf")
        require(file.length() > 0L)
    }

    fun share(context: Context, file: File) {
        validate(context, file)

        val uri = FileProvider.getUriForFile(
            context,
            context.packageName + ".financialdocuments",
            file
        )

        val intent = Intent(Intent.ACTION_SEND).apply {
            type = "application/pdf"
            putExtra(Intent.EXTRA_STREAM, uri)
            clipData = ClipData.newRawUri("AgriSmart PDF", uri)
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        }

        context.startActivity(
            Intent.createChooser(intent, "Share financial document")
        )
    }

    fun print(context: Context, file: File) {
        validate(context, file)

        val manager = context.getSystemService(
            Context.PRINT_SERVICE
        ) as PrintManager

        val adapter = object : PrintDocumentAdapter() {

            override fun onLayout(
                oldAttributes: PrintAttributes?,
                newAttributes: PrintAttributes?,
                cancellationSignal: CancellationSignal,
                callback: LayoutResultCallback,
                extras: Bundle?
            ) {
                if (cancellationSignal.isCanceled) {
                    callback.onLayoutCancelled()
                    return
                }

                val info = PrintDocumentInfo.Builder(file.name)
                    .setContentType(
                        PrintDocumentInfo.CONTENT_TYPE_DOCUMENT
                    )
                    .setPageCount(
                        PrintDocumentInfo.PAGE_COUNT_UNKNOWN
                    )
                    .build()

                callback.onLayoutFinished(
                    info, oldAttributes != newAttributes
                )
            }

            override fun onWrite(
                pages: Array<out PageRange>,
                destination: ParcelFileDescriptor,
                cancellationSignal: CancellationSignal,
                callback: WriteResultCallback
            ) {
                Thread {
                    try {
                        ParcelFileDescriptor.AutoCloseOutputStream(
                            destination
                        ).use { output ->
                            file.inputStream().use { input ->
                                val buffer = ByteArray(32768)

                                while (!cancellationSignal.isCanceled) {
                                    val count = input.read(buffer)
                                    if (count < 0) break
                                    output.write(buffer, 0, count)
                                }
                            }
                        }

                        if (cancellationSignal.isCanceled) {
                            callback.onWriteCancelled()
                        } else {
                            callback.onWriteFinished(
                                arrayOf(PageRange.ALL_PAGES)
                            )
                        }
                    } catch (e: Exception) {
                        if (cancellationSignal.isCanceled) {
                            callback.onWriteCancelled()
                        } else {
                            callback.onWriteFailed(
                                "Unable to prepare financial document."
                            )
                        }
                    }
                }.start()
            }
        }

        manager.print(
            "AgriSmart financial document",
            adapter,
            PrintAttributes.Builder()
                .setMediaSize(PrintAttributes.MediaSize.ISO_A4)
                .build()
        )
    }
}
