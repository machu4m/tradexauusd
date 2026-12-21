//+------------------------------------------------------------------+
//| XAU_Demo_EA.mq5 - demo forward-test of the XAU regime playbook    |
//| Trades only what passed the backtest (see playbook/ and reports/) |
//|   W3  Wave-3 pullback M15   TV: A (bias)  TC: B (bias)  RV: B     |
//|   AS  Asia-range breakout   TC: A (bias)  TV: B (bias)            |
//|   F4  4H two-candle + M15 FVG, with bias, any regime (grade B)    |
//| Rules copied from xau/setups.py, xau/grid.py, xau/backtest.py:    |
//| target 2R, stop to entry at +1R, entries 20:00-15:00 NY, flat by  |
//| 16:59 NY, max 2 trades/day, day stop -2R or 3 losses, week -4R,   |
//| skip if spread+$0.10 > 20% of stop, no entries +/-10 min of news. |
//| Logs every signal and every closed trade to MQL5\Files (Common).  |
//| Built for Exness XAUUSDm: server clock = UTC. DEMO ONLY.          |
//+------------------------------------------------------------------+
#property copyright "XAU Regime Playbook"
#property version   "1.00"
#include <Trade/Trade.mqh>

input group "Clock"
input int    InpServerUTCOffset = 0;      // Server time minus UTC, hours (Exness = 0)
input group "Setups"
input bool   InpW3        = true;         // Wave-3 pullback M15
input bool   InpAsia      = true;         // Asia-range breakout, London killzone
input bool   InpFVG4H     = true;         // 4H two-candle + M15 FVG
input bool   InpGradeB    = true;         // Also trade grade B cells (half risk)
input group "Risk"
input double InpRiskA     = 0.50;         // Risk % per grade A trade
input double InpRiskB     = 0.25;         // Risk % per grade B trade (incl. F4)
input int    InpMaxTrades = 2;            // Max trades per NY day
input double InpDayStopR  = -2.0;         // Stop for the day at this R
input int    InpMaxStreak = 3;            // Stop for the day after N losses in a row
input double InpWeekStopR = -4.0;         // Stop for the week at this R
input double InpSlippage  = 0.10;         // $ added to the spread in the cost check
input double InpMaxCost   = 0.20;         // Skip if cost > this share of the stop
input group "News"
input bool   InpCalendar  = true;         // Block high-impact USD events (MT5 calendar)
input int    InpNewsMins  = 10;           // Minutes either side
input string InpExtraNews = "";           // Extra NY times "2026.12.23 08:30;2026.12.24 10:00"
input group "Misc"
input long   InpMagic     = 26052101;
input string InpLogName   = "XAU_DemoEA"; // Log files: <name>_trades.csv, <name>_signals.csv

#define RANK_N 252
#define ATR_N  20
#define ER_N   20
#define SMA_N  50

CTrade trade;
string g_reg = "";
int    g_bias = 0;                        // +1 up, -1 down
double g_vr = 0, g_tr = 0, g_atr = 0;
string g_status = "";

//==================================================================== time
datetime NthSunday(int year, int mon, int n)
  {
   MqlDateTime t; ZeroMemory(t);
   t.year = year; t.mon = mon; t.day = 1;
   datetime d = StructToTime(t);
   MqlDateTime s; TimeToStruct(d, s);
   return d + ((7 - s.day_of_week) % 7 + 7 * (n - 1)) * 86400;
  }
int NYOffset(datetime utc)
  {
   MqlDateTime s; TimeToStruct(utc, s);
   datetime st = NthSunday(s.year, 3, 2) + 7 * 3600;
   datetime en = NthSunday(s.year, 11, 1) + 6 * 3600;
   return (utc >= st && utc < en) ? -4 * 3600 : -5 * 3600;
  }
datetime UtcNow()               { return TimeTradeServer() - InpServerUTCOffset * 3600; }
datetime SrvToUtc(datetime t)   { return t - InpServerUTCOffset * 3600; }
datetime UtcToSrv(datetime t)   { return t + InpServerUTCOffset * 3600; }
int SM(int hh, int mm = 0)      { return ((hh * 60 + mm - 1020) % 1440 + 1440) % 1440; }  // minutes since 17:00 NY
int SessMin(datetime utc)
  {
   MqlDateTime s; TimeToStruct(utc + NYOffset(utc), s);
   return ((s.hour * 60 + s.min - 1020) % 1440 + 1440) % 1440;
  }
int TDay(datetime utc)                       // NY trading day (rolls at 17:00 NY) as yyyymmdd
  {
   MqlDateTime s; TimeToStruct(utc + NYOffset(utc) + 7 * 3600, s);
   return s.year * 10000 + s.mon * 100 + s.day;
  }
int WeekKey(datetime utc)                    // Monday of the NY trading day
  {
   datetime t = utc + NYOffset(utc) + 7 * 3600;
   t -= t % 86400;
   MqlDateTime s; TimeToStruct(t, s);
   t -= ((s.day_of_week + 6) % 7) * 86400;
   TimeToStruct(t, s);
   return s.year * 10000 + s.mon * 100 + s.day;
  }
datetime SessionStartUtc(datetime utc)       // 20:00 NY that opened the current trading day
  {
   int off = NYOffset(utc);
   datetime ny = utc + off;
   MqlDateTime ns; TimeToStruct(ny, ns);
   datetime nyMid = ny - (ny % 86400);
   datetime a = (ns.hour >= 17) ? nyMid + 20 * 3600 : nyMid - 4 * 3600;
   return a - off;
  }

//==================================================================== state (terminal global variables survive restarts)
string GVN(string k)            { return "XDEA_" + IntegerToString(InpMagic) + "_" + k; }
double GV(string k)             { string n = GVN(k); return GlobalVariableCheck(n) ? GlobalVariableGet(n) : 0; }
void   GVSet(string k, double v){ GlobalVariableSet(GVN(k), v); }
string DK()                     { return IntegerToString(TDay(UtcNow())); }
string WK()                     { return IntegerToString(WeekKey(UtcNow())); }

//==================================================================== logs
void AppendCsv(string suffix, string header, string line)
  {
   string f = InpLogName + "_" + suffix + ".csv";
   int h = FileOpen(f, FILE_READ | FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON | FILE_SHARE_READ);
   if(h == INVALID_HANDLE) { Print("log open failed ", f, " ", GetLastError()); return; }
   if(FileSize(h) == 0) FileWriteString(h, header + "\r\n");
   FileSeek(h, 0, SEEK_END);
   FileWriteString(h, line + "\r\n");
   FileClose(h);
  }
string D2(double v) { return DoubleToString(v, 2); }
string TS(datetime t) { return TimeToString(t, TIME_DATE | TIME_MINUTES); }

//==================================================================== regime (same maths as xau/regime.py and the panel)
bool ComputeRegime()
  {
   MqlRates r[];
   ArraySetAsSeries(r, false);
   int n = CopyRates(_Symbol, PERIOD_D1, 0, 480, r);
   if(n < 340) return false;
   double h[], l[], c[];
   ArrayResize(h, n); ArrayResize(l, n); ArrayResize(c, n);
   int m = 0;
   for(int i = 0; i < n - 1; i++)            // r[n-1] is today's unfinished bar
     {
      MqlDateTime s; TimeToStruct(r[i].time, s);
      if(s.day_of_week == 0)
        {
         if(i + 1 < n - 1)
           { r[i + 1].open = r[i].open; r[i + 1].high = MathMax(r[i + 1].high, r[i].high);
             r[i + 1].low = MathMin(r[i + 1].low, r[i].low); }
         continue;
        }
      h[m] = r[i].high; l[m] = r[i].low; c[m] = r[i].close; m++;
     }
   if(m < RANK_N + ATR_N + 2) return false;
   double atrp[], er[];
   ArrayResize(atrp, m); ArrayResize(er, m);
   for(int k = 0; k < m; k++)
     {
      atrp[k] = EMPTY_VALUE; er[k] = EMPTY_VALUE;
      if(k >= ATR_N)
        {
         double s = 0;
         for(int j = k - ATR_N + 1; j <= k; j++)
            s += MathMax(h[j] - l[j], MathMax(MathAbs(h[j] - c[j - 1]), MathAbs(l[j] - c[j - 1])));
         atrp[k] = s / ATR_N / c[k];
        }
      if(k >= ER_N)
        {
         double path = 0;
         for(int j = k - ER_N + 1; j <= k; j++) path += MathAbs(c[j] - c[j - 1]);
         er[k] = path > 0 ? MathAbs(c[k] - c[k - ER_N]) / path : 0;
        }
     }
   int last = m - 1, cv = 0, ct = 0;
   for(int j = last - RANK_N; j < last; j++)
     { if(atrp[j] <= atrp[last]) cv++; if(er[j] <= er[last]) ct++; }
   g_vr = (double)cv / RANK_N;
   g_tr = (double)ct / RANK_N;
   double sma = 0;
   for(int j = last - SMA_N + 1; j <= last; j++) sma += c[j];
   sma /= SMA_N;
   g_atr = atrp[last] * c[last];
   bool isTrend = g_tr >= 0.5, isVol = g_vr >= 0.5;
   g_reg  = isTrend ? (isVol ? "TV" : "TC") : (isVol ? "RV" : "RC");
   g_bias = c[last] > sma ? 1 : -1;
   return true;
  }

//==================================================================== helpers
void WilderATR(const double &h[], const double &l[], const double &c[], int n, double &atr[])
  {
   ArrayResize(atr, n);
   double y = h[0] - l[0];
   for(int i = 0; i < n; i++)
     {
      double tr = (i == 0) ? h[0] - l[0] : MathMax(h[i] - l[i], MathMax(MathAbs(h[i] - c[i - 1]), MathAbs(l[i] - c[i - 1])));
      y = (i == 0) ? tr : y + (tr - y) / 14.0;
      atr[i] = (i >= 13) ? y : EMPTY_VALUE;
     }
  }
int LoadRates(ENUM_TIMEFRAMES tf, int count, MqlRates &r[], double &h[], double &l[], double &c[], double &atr[])
  {
   ArraySetAsSeries(r, false);
   int n = CopyRates(_Symbol, tf, 1, count, r);   // closed bars only, oldest first
   if(n <= 0) return 0;
   ArrayResize(h, n); ArrayResize(l, n); ArrayResize(c, n);
   for(int i = 0; i < n; i++) { h[i] = r[i].high; l[i] = r[i].low; c[i] = r[i].close; }
   WilderATR(h, l, c, n, atr);
   return n;
  }
double Lots(double riskPct, double stopDist)
  {
   double cs = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_CONTRACT_SIZE);
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(stopDist <= 0 || cs <= 0 || step <= 0) return 0;
   double lots = AccountInfoDouble(ACCOUNT_EQUITY) * riskPct / 100.0 / (stopDist * cs);
   lots = MathFloor(lots / step) * step;
   lots = MathMin(lots, SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX));
   return lots < SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN) ? 0 : lots;
  }
double NP(double p) { return NormalizeDouble(p, _Digits); }
bool Mine(long magic) { return magic == InpMagic; }

int PendingCount(string tag = "")
  {
   int k = 0;
   for(int i = OrdersTotal() - 1; i >= 0; i--)
     {
      ulong t = OrderGetTicket(i);
      if(t == 0 || !Mine(OrderGetInteger(ORDER_MAGIC)) || OrderGetString(ORDER_SYMBOL) != _Symbol) continue;
      if(tag == "" || StringFind(OrderGetString(ORDER_COMMENT), tag) == 0) k++;
     }
   return k;
  }
void DeletePendings(string tag = "")
  {
   for(int i = OrdersTotal() - 1; i >= 0; i--)
     {
      ulong t = OrderGetTicket(i);
      if(t == 0 || !Mine(OrderGetInteger(ORDER_MAGIC)) || OrderGetString(ORDER_SYMBOL) != _Symbol) continue;
      if(tag == "" || StringFind(OrderGetString(ORDER_COMMENT), tag) == 0) trade.OrderDelete(t);
     }
  }

//==================================================================== news
datetime g_newsCheckedAt = 0;
bool     g_newsBlocked = false;
bool ExtraNewsHit(datetime utc)
  {
   if(InpExtraNews == "") return false;
   string parts[];
   int k = StringSplit(InpExtraNews, ';', parts);
   for(int i = 0; i < k; i++)
     {
      StringTrimLeft(parts[i]); StringTrimRight(parts[i]);
      if(parts[i] == "") continue;
      datetime ny = StringToTime(parts[i]);
      datetime evUtc = ny - NYOffset(ny + 5 * 3600);
      if(MathAbs((long)(utc - evUtc)) <= InpNewsMins * 60) return true;
     }
   return false;
  }
bool NewsBlocked(datetime utc)
  {
   if(ExtraNewsHit(utc)) return true;
   if(MQLInfoInteger(MQL_TESTER))            // calendar is not available in the tester: NFP stand-in
     {
      datetime ny = utc + NYOffset(utc);
      MqlDateTime s; TimeToStruct(ny, s);
      int mins = s.hour * 60 + s.min;
      return s.day_of_week == 5 && s.day <= 7 && MathAbs(mins - 510) <= InpNewsMins;
     }
   if(!InpCalendar) return false;
   if(utc - g_newsCheckedAt < 30) return g_newsBlocked;
   g_newsCheckedAt = utc;
   g_newsBlocked = false;
   MqlCalendarValue v[];
   datetime srv = UtcToSrv(utc);
   if(CalendarValueHistory(v, srv - InpNewsMins * 60, srv + InpNewsMins * 60, NULL, "USD") > 0)
      for(int i = 0; i < ArraySize(v); i++)
        {
         MqlCalendarEvent ev;
         if(CalendarEventById(v[i].event_id, ev) && ev.importance == CALENDAR_IMPORTANCE_HIGH)
           { g_newsBlocked = true; break; }
        }
   return g_newsBlocked;
  }

//==================================================================== risk lock
string LockReason()
  {
   if(GV("dR_" + DK()) <= InpDayStopR + 1e-9) return "day stop -2R hit";
   if(GV("ls_" + DK()) >= InpMaxStreak) return "3 losses in a row";
   if(GV("wR_" + WK()) <= InpWeekStopR + 1e-9) return "week stop -4R hit";
   return "";
  }

//==================================================================== entry
// kind: 0 = market now, 1 = stop order at level (market if already through it)
bool TryEnter(string tag, string grade, int s, int kind, double level, double stop, double cancel, string ctx)
  {
   datetime utc = UtcNow();
   int sm = SessMin(utc);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   bool through = kind == 1 && ((s > 0 && ask >= level) || (s < 0 && bid <= level));
   bool market = kind == 0 || through;
   double entry = market ? (s > 0 ? ask : bid) : level;
   double risk = (entry - stop) * s;
   double cost = (ask - bid) + InpSlippage;
   double riskPct = grade == "A" ? InpRiskA : InpRiskB;
   double lots = risk > 0 ? Lots(riskPct, risk) : 0;
   string why = "", lock = LockReason();
   if(!(sm >= SM(20) && sm < SM(15)))                  why = "outside 20:00-15:00 NY";
   else if(NewsBlocked(utc))                           why = "news window";
   else if(lock != "")                                 why = lock;
   else if(GV("n_" + DK()) + PendingCount() >= InpMaxTrades) why = "max trades today";
   else if(!(risk > 0))                                why = "stop on wrong side";
   else if(cost > InpMaxCost * risk)                   why = "cost > 20% of stop";
   else if(lots <= 0)                                  why = "lot below minimum";

   string line = StringFormat("%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s",
                              TS(utc), DK(), g_reg, g_bias > 0 ? "up" : "down", tag, grade,
                              s > 0 ? "long" : "short", market ? "market" : "stop", D2(entry), D2(stop),
                              cancel > 0 ? D2(cancel) : "", D2(risk), D2(ask - bid), DoubleToString(lots, 2),
                              (why == "" ? "SENT" : "SKIP " + why) + (ctx == "" ? "" : " | " + ctx));
   AppendCsv("signals", "time_utc,tday,regime,bias,setup,grade,side,order,entry,stop,cancel,risk_usd,spread,lots,decision",
             line);
   if(why != "") return false;

   double tp = entry + s * 2.0 * risk;
   string cmt = cancel > 0 ? StringFormat("%s%s c%.2f", tag, grade, cancel) : tag + grade;
   bool ok;
   if(market)
      ok = s > 0 ? trade.Buy(lots, _Symbol, 0, NP(stop), NP(tp), cmt) : trade.Sell(lots, _Symbol, 0, NP(stop), NP(tp), cmt);
   else
      ok = s > 0 ? trade.BuyStop(lots, NP(level), _Symbol, NP(stop), NP(tp), ORDER_TIME_GTC, 0, cmt)
                 : trade.SellStop(lots, NP(level), _Symbol, NP(stop), NP(tp), ORDER_TIME_GTC, 0, cmt);
   if(!ok) Print(tag, " order failed: ", trade.ResultRetcode(), " ", trade.ResultRetcodeDescription());
   return ok;
  }

//==================================================================== setup 1: Wave-3 pullback M15 (xau/setups.py wave3)
void ScanW3()
  {
   if(!InpW3) return;
   string grade = ""; bool biasOnly = true;
   if(g_reg == "TV") grade = "A";
   else if(g_reg == "TC" && InpGradeB) grade = "B";
   else if(g_reg == "RV" && InpGradeB) { grade = "B"; biasOnly = false; }
   if(grade == "") return;

   MqlRates r[]; double h[], l[], c[], atr[];
   int n = LoadRates(PERIOD_M15, 1500, r, h, l, c, atr);
   if(n < 300) return;
   const double K = 3.0, RMIN = 0.382, RMAX = 0.786, BUF = 0.1;
   const int MAXW = 48;
   // ATR zigzag: pivots (bar, price, direction, confirm bar)
   int pi[], ps[], pc[]; double pp[];
   int np = 0, d = 1, ei = 0; double ext = h[0];
   for(int i = 1; i < n; i++)
     {
      double a = atr[i]; bool ok = a != EMPTY_VALUE;
      if(d == 1)
        {
         if(h[i] >= ext) { ext = h[i]; ei = i; }
         else if(ok && l[i] <= ext - K * a)
           { ArrayResize(pi, np + 1); ArrayResize(pp, np + 1); ArrayResize(ps, np + 1); ArrayResize(pc, np + 1);
             pi[np] = ei; pp[np] = ext; ps[np] = 1; pc[np] = i; np++; d = -1; ext = l[i]; ei = i; }
        }
      else
        {
         if(l[i] <= ext) { ext = l[i]; ei = i; }
         else if(ok && h[i] >= ext + K * a)
           { ArrayResize(pi, np + 1); ArrayResize(pp, np + 1); ArrayResize(ps, np + 1); ArrayResize(pc, np + 1);
             pi[np] = ei; pp[np] = ext; ps[np] = -1; pc[np] = i; np++; d = 1; ext = h[i]; ei = i; }
        }
     }
   int L = n - 1;                                  // last closed bar; the order lives in bar L+1
   for(int j = 1; j < np; j++)
     {
      int p1i = pi[j], s = ps[j], ic = pc[j];
      double p1 = pp[j], p0 = pp[j - 1];
      double w1 = (p1 - p0) * s;
      if(w1 <= 0 || ic > L || ic + MAXW <= L) continue;
      if(biasOnly && s != g_bias) continue;
      bool broken = false; double p2 = 0;
      if(ic > p1i)
        {
         p2 = s > 0 ? l[p1i + 1] : h[p1i + 1];
         for(int q = p1i + 1; q <= ic; q++)
           {
            if((s > 0 && h[q] >= p1) || (s < 0 && l[q] <= p1)) broken = true;
            p2 = s > 0 ? MathMin(p2, l[q]) : MathMax(p2, h[q]);
           }
        }
      else p2 = s > 0 ? l[ic] : h[ic];
      if(broken) continue;
      int i = ic;
      while(i <= L)
        {
         double retr = (p1 - p2) * s / w1;
         if((p2 - p0) * s <= 0 || retr > RMAX) break;
         if(i == L)
           {
            if(retr >= RMIN)
               TryEnter("W3", grade, s, 1, p1, p2 - s * BUF * atr[L], p2,
                        StringFormat("P0 %.2f P1 %.2f P2 %.2f retr %.2f", p0, p1, p2, retr));
            break;
           }
         int jn = i + 1;
         if((s > 0 && h[jn] >= p1) || (s < 0 && l[jn] <= p1)) break;
         p2 = s > 0 ? MathMin(p2, l[jn]) : MathMax(p2, h[jn]);
         i = jn;
        }
     }
  }

//==================================================================== setup 2: Asia-range breakout (xau/setups.py asia_break)
int g_asiaDone = 0;
void ScanAsia()
  {
   if(!InpAsia) return;
   datetime utc = UtcNow();
   int sm = SessMin(utc);
   if(sm < SM(2, 5) || sm > SM(5, 5)) return;
   int day = TDay(utc);
   if(g_asiaDone == day || GV("as_" + IntegerToString(day)) > 0) return;
   string grade = g_reg == "TC" ? "A" : (g_reg == "TV" && InpGradeB ? "B" : "");

   datetime a = SessionStartUtc(utc), z = a + 4 * 3600, kS = a + 6 * 3600, kE = a + 9 * 3600;
   double hi[], lo[];
   if(CopyHigh(_Symbol, PERIOD_M1, UtcToSrv(a), UtcToSrv(z) - 1, hi) <= 0 ||
      CopyLow(_Symbol, PERIOD_M1, UtcToSrv(a), UtcToSrv(z) - 1, lo) <= 0) return;
   double H = hi[ArrayMaximum(hi)], Lw = lo[ArrayMinimum(lo)], mid = (H + Lw) / 2;
   MqlRates b[];
   ArraySetAsSeries(b, false);
   datetime srvNow = UtcToSrv(utc);
   int nb = CopyRates(_Symbol, PERIOD_M5, UtcToSrv(kS), UtcToSrv(kE) - 1, b);
   for(int i = 0; i < nb; i++)
     {
      if(b[i].time + 300 > srvNow) break;                 // still forming
      int s = b[i].close > H ? 1 : (b[i].close < Lw ? -1 : 0);
      if(s == 0) continue;
      g_asiaDone = day;                                    // first breakout of the window only
      GVSet("as_" + IntegerToString(day), 1);
      if(b[i].time + 600 <= srvNow) return;                // happened before the EA saw it
      string ctx = StringFormat("Asia H %.2f L %.2f mid %.2f", H, Lw, mid);
      double rk = (b[i].close - mid) * s;
      if(grade == "" || s != g_bias || rk < 0.05 * g_atr || rk > 0.5 * g_atr)
        {
         string why = grade == "" ? "no edge in regime" : (s != g_bias ? "against bias" : "stop size vs ATR");
         AppendCsv("signals", "time_utc,tday,regime,bias,setup,grade,side,order,entry,stop,cancel,risk_usd,spread,lots,decision",
                   StringFormat("%s,%d,%s,%s,AS,%s,%s,market,%s,%s,,%s,,,SKIP %s | %s", TS(utc), day, g_reg,
                                g_bias > 0 ? "up" : "down", grade, s > 0 ? "long" : "short", D2(b[i].close), D2(mid),
                                D2(rk), why, ctx));
         return;
        }
      TryEnter("AS", grade, s, 0, 0, mid, 0, ctx);
      return;
     }
  }

//==================================================================== setup 3: 4H two-candle + M15 FVG (xau/grid.py g2, gap 0.25, market, pad 0.1, bias)
void ScanFVG4H()
  {
   if(!InpFVG4H) return;
   MqlRates q[];
   ArraySetAsSeries(q, false);
   if(CopyRates(_Symbol, PERIOD_H4, 1, 2, q) != 2) return;      // q[0] = candle A, q[1] = candle B
   double rA = q[0].high - q[0].low;
   if(rA <= 0 || MathAbs(q[0].close - q[0].open) < 0.5 * rA) return;
   if(!(q[0].low < q[1].close && q[1].close < q[0].high)) return;
   bool up = q[1].high > q[0].high, dn = q[1].low < q[0].low;
   if(up == dn) return;
   int s = up ? -1 : 1;
   if(s != g_bias) return;
   double ext = s < 0 ? q[1].high : q[1].low;
   datetime cStart = q[1].time + 4 * 3600;                     // candle C (forming now)

   MqlRates r[]; double h[], l[], c[], atr[];
   int n = LoadRates(PERIOD_M15, 400, r, h, l, c, atr);
   if(n < 50) return;
   int L = n - 1, j0 = -1;
   for(int j = 0; j < n; j++) if(r[j].time >= cStart) { j0 = j; break; }
   if(j0 < 0) return;
   j0 = MathMax(j0, 2);
   for(int j = j0; j <= L; j++)
     {
      if(atr[j] == EMPTY_VALUE) continue;
      double top = s < 0 ? l[j - 2] : l[j], bot = s < 0 ? h[j] : h[j - 2];
      if(!(top - bot > MathMax(0.25 * atr[j], 0))) continue;
      double mid = (top + bot) / 2;
      if(!(q[1].low <= mid && mid <= q[1].high)) continue;
      string key = "f4_" + IntegerToString((long)r[L].time);
      if(j == L && GV(key) == 0)                                // first FVG of candle C just closed
        {
         GVSet(key, 1);
         TryEnter("F4", "B", s, 0, 0, ext - s * 0.1 * atr[j], 0,
                  StringFormat("A %s B ext %.2f FVG %.2f-%.2f", TS(q[0].time), ext, bot, top));
        }
      return;
     }
  }

//==================================================================== management
void Manage()
  {
   datetime utc = UtcNow();
   int sm = SessMin(utc);
   bool flatTime = sm >= SM(16, 59) || sm < SM(20);
   if(sm >= SM(15) || sm < SM(20) || NewsBlocked(utc) || LockReason() != "") DeletePendings();
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   // W3 cancel: price breaks P2 before the fill
   for(int i = OrdersTotal() - 1; i >= 0; i--)
     {
      ulong t = OrderGetTicket(i);
      if(t == 0 || !Mine(OrderGetInteger(ORDER_MAGIC)) || OrderGetString(ORDER_SYMBOL) != _Symbol) continue;
      string cm = OrderGetString(ORDER_COMMENT);
      int p = StringFind(cm, " c");
      if(p < 0) continue;
      double cancel = StringToDouble(StringSubstr(cm, p + 2));
      long type = OrderGetInteger(ORDER_TYPE);
      if((type == ORDER_TYPE_BUY_STOP && bid < cancel) || (type == ORDER_TYPE_SELL_STOP && bid > cancel))
         trade.OrderDelete(t);
     }
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong t = PositionGetTicket(i);
      if(t == 0 || !Mine(PositionGetInteger(POSITION_MAGIC)) || PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if(flatTime) { trade.PositionClose(t); continue; }
      double op = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL), tp = PositionGetDouble(POSITION_TP);
      int s = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
      double risk = (op - sl) * s;
      if(risk <= _Point) continue;                              // already at breakeven
      if((bid - op) * s >= risk) trade.PositionModify(t, NP(op), tp);   // +1R: stop to entry
     }
  }

void OnTradeTransaction(const MqlTradeTransaction &tr, const MqlTradeRequest &rq, const MqlTradeResult &rs)
  {
   if(tr.type != TRADE_TRANSACTION_DEAL_ADD || !HistoryDealSelect(tr.deal)) return;
   if(!Mine(HistoryDealGetInteger(tr.deal, DEAL_MAGIC))) return;
   long entryType = HistoryDealGetInteger(tr.deal, DEAL_ENTRY);
   long pos = HistoryDealGetInteger(tr.deal, DEAL_POSITION_ID);
   if(entryType == DEAL_ENTRY_IN)
     {
      GVSet("n_" + DK(), GV("n_" + DK()) + 1);
      if(PositionSelectByTicket(pos))
         GVSet("risk_" + IntegerToString(pos), MathAbs(PositionGetDouble(POSITION_PRICE_OPEN) - PositionGetDouble(POSITION_SL)));
      return;
     }
   if(entryType != DEAL_ENTRY_OUT && entryType != DEAL_ENTRY_OUT_BY) return;
   double exitPx = HistoryDealGetDouble(tr.deal, DEAL_PRICE);
   double vol = HistoryDealGetDouble(tr.deal, DEAL_VOLUME);
   double pnl = HistoryDealGetDouble(tr.deal, DEAL_PROFIT) + HistoryDealGetDouble(tr.deal, DEAL_COMMISSION) +
                HistoryDealGetDouble(tr.deal, DEAL_SWAP);
   long reason = HistoryDealGetInteger(tr.deal, DEAL_REASON);
   datetime closeT = (datetime)HistoryDealGetInteger(tr.deal, DEAL_TIME);
   double risk = GV("risk_" + IntegerToString(pos));
   string cmt = ""; double entryPx = 0; datetime openT = 0; int s = 0;
   if(HistorySelectByPosition(pos))
      for(int i = 0; i < HistoryDealsTotal(); i++)
        {
         ulong d = HistoryDealGetTicket(i);
         if(HistoryDealGetInteger(d, DEAL_ENTRY) != DEAL_ENTRY_IN) continue;
         cmt = HistoryDealGetString(d, DEAL_COMMENT);
         entryPx = HistoryDealGetDouble(d, DEAL_PRICE);
         openT = (datetime)HistoryDealGetInteger(d, DEAL_TIME);
         s = HistoryDealGetInteger(d, DEAL_TYPE) == DEAL_TYPE_BUY ? 1 : -1;
         pnl += HistoryDealGetDouble(d, DEAL_COMMISSION);
        }
   double cs = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_CONTRACT_SIZE);
   double R = (risk > 0 && vol > 0) ? pnl / (risk * cs * vol) : 0;
   string outcome = reason == DEAL_REASON_TP ? "target" :
                    reason == DEAL_REASON_SL ? (MathAbs(exitPx - entryPx) < 0.3 * risk ? "breakeven" : "stop") :
                    reason == DEAL_REASON_EXPERT ? "time" : "other";
   GVSet("dR_" + DK(), GV("dR_" + DK()) + R);
   GVSet("wR_" + WK(), GV("wR_" + WK()) + R);
   if(R < -0.1) GVSet("ls_" + DK(), GV("ls_" + DK()) + 1);
   else if(R > 0.1) GVSet("ls_" + DK(), 0);
   GlobalVariableDel(GVN("risk_" + IntegerToString(pos)));
   string setup = StringSubstr(cmt, 0, 2), grade = StringSubstr(cmt, 2, 1);
   AppendCsv("trades", "close_utc,tday,setup,grade,regime,bias,side,open_utc,entry,stop_dist,exit,lots,pnl_usd,R,outcome",
             StringFormat("%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s", TS(SrvToUtc(closeT)), DK(), setup, grade, g_reg,
                          g_bias > 0 ? "up" : "down", s > 0 ? "long" : "short", TS(SrvToUtc(openT)), D2(entryPx), D2(risk),
                          D2(exitPx), DoubleToString(vol, 2), D2(pnl), DoubleToString(R, 3), outcome));
  }

//==================================================================== main loop
void Run()
  {
   static datetime lastD1 = 0, lastM15 = 0, lastM5 = 0;
   datetime d1 = iTime(_Symbol, PERIOD_D1, 0);
   if(d1 != lastD1 && ComputeRegime()) lastD1 = d1;
   if(g_reg == "") return;
   Manage();
   datetime m15 = iTime(_Symbol, PERIOD_M15, 0), m5 = iTime(_Symbol, PERIOD_M5, 0);
   if(m15 != lastM15 && m15 > 0)
     {
      lastM15 = m15;
      DeletePendings("W3");                 // a W3 stop order lives for one M15 bar only
      ScanW3();
      ScanFVG4H();
     }
   if(m5 != lastM5 && m5 > 0) { lastM5 = m5; ScanAsia(); }

   datetime utc = UtcNow();
   string lock = LockReason();
   Comment(StringFormat("XAU Demo EA | NY day %s | regime %s bias %s (vol %.2f trend %.2f, ATR %.1f)\n"
                        "trades today %.0f/%d | day %.2fR | week %.2fR | streak %.0f | %s%s",
                        DK(), g_reg, g_bias > 0 ? "UP" : "DOWN", g_vr, g_tr, g_atr,
                        GV("n_" + DK()), InpMaxTrades, GV("dR_" + DK()), GV("wR_" + WK()), GV("ls_" + DK()),
                        lock == "" ? "trading allowed" : "LOCKED: " + lock,
                        NewsBlocked(utc) ? " | NEWS WINDOW" : ""));
  }

int OnInit()
  {
   if(AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_REAL)
     { Alert("XAU_Demo_EA is for DEMO accounts only. Removed."); return INIT_FAILED; }
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetTypeFillingBySymbol(_Symbol);
   trade.SetDeviationInPoints(300);
   EventSetTimer(5);
   ComputeRegime();
   Run();
   return INIT_SUCCEEDED;
  }
void OnDeinit(const int reason) { EventKillTimer(); Comment(""); }
void OnTick()  { Run(); }
void OnTimer() { Run(); }
//+------------------------------------------------------------------+
