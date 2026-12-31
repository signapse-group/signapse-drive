package com.signapse.drive.lab

import android.app.Instrumentation
import android.app.Activity
import android.os.Bundle
import java.io.File

/** Background file replay in the app's own process. No launcher, display, or mic. */
class StreamProbe : Instrumentation() {
    override fun onCreate(arguments: Bundle?) {
        super.onCreate(arguments)
        start()
    }
    override fun onStart() {
        val ctx = targetContext
        val dir = ctx.filesDir
        val req = File(dir,"batch")
        val result = try {
            val args = req.readText().trim().split(" ")
            check(req.delete())
            check(args.take(5) == listOf("vi-opt","1","human","ONSET","5"))
            check(args.size == 5 || (args.size == 6 && args.last() == "TRACE"))
            val probe = if (args.size == 6) MemoryProbe() else null
            val engine = Benchmark(ctx) { probe?.loaded() }
            fun replay() = engine.run("vi-opt",1,Profile.ONSET,false,true,null,5)
            probe?.measure(true,::replay) ?: replay()
        } catch (e: Exception) {
            android.util.Log.e("StreamProbe",e.javaClass.simpleName,e)
            "ERROR ${e.javaClass.simpleName}"
        }
        val tmp = File(dir,"report.tmp")
        tmp.writeText(result)
        check(tmp.renameTo(File(dir,"report")))
        finish(if (result.startsWith("ERROR")) Activity.RESULT_CANCELED else Activity.RESULT_OK, Bundle())
    }
}
