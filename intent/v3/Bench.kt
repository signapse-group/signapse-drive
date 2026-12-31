package com.signapse.drive.intent
import java.io.File
import kotlin.math.abs

private data class Trial(val row:List<String>,val s:Candidate,val f:Candidate)

fun main(args:Array<String>) {
    val dir=File(args.single())
    val cases=File(dir,"cases.csv").readLines().map { it.split(",") }
    File(dir,"android.csv").printWriter().use { out ->
        out.println("method,split,expected,text,slot,prediction,gap,decision,parameter,reason")
        for(v in 2..3){
            val folder=File(dir,"v$v")
            val svm=IntentVi(folder)
            val ft=FastText(folder)
            val trials=cases.map { row ->
                val w=tokenize(row[2])
                val s=svm.classify(w)
                val f=ft.classify(w)
                val k=4+3*(v-2)
                check(s.label==row[k]) { "SVM $v ${row[2]}" }
                check(f.label==row[k+1] && abs(f.gap-row[k+2].toDouble())<0.0001) {
                    "fastText $v ${row[2]} $f ${row[k+1]} ${row[k+2]}"
                }
                Trial(row,s,f)
            }
            val dev=trials.filter { it.row[0]=="dev" }
            val weight=Fusion.weights.maxBy { w -> dev.count { Fusion.mixed(it.s,it.f,w).label==it.row[1] } }
            println("parity v$v ${trials.size} weight=$weight")
            for((row,s,f) in trials){
                val words=tokenize(row[2])
                val methods=mutableMapOf("v${v}SVM" to s,"v${v}FT" to f)
                if(v==3) {
                    val mix=Fusion.mixed(s,f,weight)
                    methods["mix"]=mix
                    methods["route"]=Fusion.route(s,f)
                    methods["agree"]=if(s.label==f.label) mix else Candidate("DEFER",0.0)
                }
                if(v==3) {
                    val (c,d)=IntentV3.combine(words,s,f,weight)
                    out.println(listOf("hybrid",row[0],row[1],row[2],row[3],c.label,c.gap,d.label?:"-",d.parameter?:"-",d.reason).joinToString(","))
                }
                for((name,c) in methods){
                    val d=Policy.decide(words,c,.4)
                    out.println(listOf(name,row[0],row[1],row[2],row[3],c.label,c.gap,d.label?:"-",d.parameter?:"-",d.reason).joinToString(","))
                }
            }
            val test=cases.filter { it[0]=="test" }
            val methods=if(v==2) listOf("SVM","FT") else listOf("SVM","FT","mix","hybrid")
            for(name in methods){
                val times=LongArray(5*test.size)
                for(i in times.indices){
                    val x=test[i%test.size][2]
                    val start=System.nanoTime()
                    val w=tokenize(x)
                    if(name=="hybrid"){
                        IntentV3.combine(w,svm.classify(w),ft.classify(w),weight)
                        times[i]=System.nanoTime()-start
                        continue
                    }
                    val c=when(name){
                        "SVM"->svm.classify(w)
                        "FT"->ft.classify(w)
                        else->Fusion.mixed(svm.classify(w),ft.classify(w),weight)
                    }
                    Policy.decide(w,c,.4)
                    times[i]=System.nanoTime()-start
                }
                times.sort()
                println("v$v,$name,${times[times.size/2]/1000.0},${times[times.size*95/100]/1000.0}")
            }
        }
    }
}
