package com.scoresense.app

import org.json.JSONArray
import java.util.Random

/** The picker behind the ProofPick widget: n games, not yet started, whose prices multiply to about the total you asked for, chosen for the best chance that they all win. */
object Picker {
    data class Leg(
        val sport: String, val d: String, val h: String, val a: String,
        val team: String, val label: String, val odds: Double, val letter: String,
        val p: Double, val k: Long, val lg: String
    )

    class Result(val legs: List<Leg>, val close: Boolean)

    private const val TOLERANCE = 1.10

    fun parse(arr: JSONArray): List<Leg> {
        val out = ArrayList<Leg>()
        for (i in 0 until arr.length()) {
            val o = arr.optJSONObject(i) ?: continue
            out.add(
                Leg(
                    o.optString("sport"), o.optString("d"), o.optString("h"), o.optString("a"),
                    o.optString("team"), o.optString("label"), o.optDouble("odds", 0.0), o.optString("letter"),
                    o.optDouble("p", 0.0), o.optLong("k", 0L), o.optString("lg")
                )
            )
        }
        return out
    }

    fun total(legs: List<Leg>): Double {
        var t = 1.0
        for (l in legs) t *= l.odds
        return t
    }

    /** The chance that every game in the set wins (the chances multiplied). */
    fun chance(legs: List<Leg>): Double {
        var t = 1.0
        for (l in legs) t *= l.p
        return t
    }

    /** What a ticket pays back on average per 1 staked: the chance that all win times the total price. Below 1.00 the price taken out by the bookmaker is bigger than the edge. */
    fun ev(legs: List<Leg>): Double = chance(legs) * total(legs)

    /** One game per league: a game with no league listed counts as its own league. */
    private fun leagueKey(l: Leg): String = if (l.lg.isEmpty()) l.d + "|" + l.h + "|" + l.a else l.sport + "|" + l.lg

    /**
     * Never two games from the same league in one set.
     * Games that have started (kick-off at or before now) are never used. Among sets whose total is within 10% of the target, one of the
     * best ones (highest average return per 1 staked, which counts the price taken out as well as the chance that all win) is picked at random, so each shuffle differs but stays strong.
     * When no set is that close, the nearest set found.
     */
    fun pick(pool: List<Leg>, target: Double, n: Int, rnd: Random, now: Long, today: String = java.text.SimpleDateFormat("yyyy-MM-dd", java.util.Locale.US).format(java.util.Date(now)), tries: Int = 3000): Result? {
        val open = pool.filter { it.k > now && it.d == today }
        if (n < 1 || target <= 1.0 || open.size < n) return null
        if (open.map { leagueKey(it) }.toSet().size < n) return null
        val byChance = open.sortedByDescending { it.p }
        val strong = byChance.subList(0, Math.max(n, (byChance.size * 6) / 10))
        val limit = Math.log(TOLERANCE)
        val good = ArrayList<List<Leg>>()
        var nearest: List<Leg>? = null
        var nearestErr = Double.MAX_VALUE
        for (round in 0 until 2) {
            val src = if (round == 0) open else strong
            if (src.size < n) continue
            val idx = IntArray(src.size) { it }
            for (t in 0 until tries) {
                for (i in src.size - 1 downTo 1) {
                    val j = rnd.nextInt(i + 1)
                    val tmp = idx[i]; idx[i] = idx[j]; idx[j] = tmp
                }
                val legs = ArrayList<Leg>(n)
                val usedLeagues = HashSet<String>()
                for (i in idx) {
                    if (legs.size == n) break
                    val l = src[i]
                    if (usedLeagues.add(leagueKey(l))) legs.add(l)
                }
                if (legs.size < n) continue
                val err = Math.abs(Math.log(total(legs) / target))
                if (err < nearestErr) { nearestErr = err; nearest = legs }
                if (err <= limit) good.add(legs)
            }
        }
        if (good.isNotEmpty()) {
            good.sortByDescending { ev(it) }
            val top = Math.max(3, good.size / 10)
            return Result(good[rnd.nextInt(Math.min(top, good.size))], true)
        }
        return if (nearest != null) Result(nearest, false) else null
    }
}
