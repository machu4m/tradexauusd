//+------------------------------------------------------------------+
//| XAU_Regime_Panel.mq5 - regime-aware XAUUSD playbook panel         |
//| Daily regime (same maths as xau/regime.py), allowed setups,       |
//| Dubai session clock, Asia range and London-KZ breakout alert.     |
//| Built for Exness XAUUSDm: server clock = UTC (set offset if not). |
//+------------------------------------------------------------------+
#property copyright "XAU Regime Playbook"
#property version   "1.00"
#property indicator_chart_window
#property indicator_plots 0

input int              InpServerUTCOffset = 0;      // Server time minus UTC, hours (Exness = 0)
input double           InpRiskA      = 0.50;        // Risk % per trade, grade A setups
input double           InpRiskB      = 0.25;        // Risk % per trade, grade B setups
input double           InpSlippage   = 0.10;        // $ slippage added to the spread
input bool             InpAlerts     = true;        // Alert on Asia breakout (when allowed)
input ENUM_BASE_CORNER InpCorner     = CORNER_LEFT_UPPER;
input int              InpFontSize   = 9;

#define RANK_N 252
#define ATR_N  20
#define ER_N   20
#define SMA_N  50
#define PFX    "XRP_"

string   g_reg = "", g_bias = "";
double   g_vr = 0, g_tr = 0, g_atr = 0, g_atrp = 0, g_sma = 0, g_cls = 0;
datetime g_regBar = 0, g_alertDay = 0;

//--- calendar helpers ------------------------------------------------
datetime NthSunday(int year, int mon, int n)
  {
   MqlDateTime t; ZeroMemory(t);
   t.year = year; t.mon = mon; t.day = 1;
   datetime d = StructToTime(t);
   MqlDateTime s; TimeToStruct(d, s);
   return d + ((7 - s.day_of_week) % 7 + 7 * (n - 1)) * 86400;
  }
int NYOffset(datetime utc)   // seconds to add to UTC to get New York time
  {
   MqlDateTime s; TimeToStruct(utc, s);
   datetime st = NthSunday(s.year, 3, 2) + 7 * 3600;   // 2nd Sunday March, 02:00 EST
   datetime en = NthSunday(s.year, 11, 1) + 6 * 3600;  // 1st Sunday November, 02:00 EDT
   return (utc >= st && utc < en) ? -4 * 3600 : -5 * 3600;
  }
string HM(datetime t) { return TimeToString(t, TIME_MINUTES); }
datetime UtcNow()     { return TimeTradeServer() - InpServerUTCOffset * 3600; }
datetime ToSrv(datetime utc) { return utc + InpServerUTCOffset * 3600; }

//--- regime ----------------------------------------------------------
bool ComputeRegime()
  {
   MqlRates r[];
   ArraySetAsSeries(r, false);
   int n = CopyRates(_Symbol, PERIOD_D1, 0, 480, r);
   if(n < 340) return false;
   double o[], h[], l[], c[];
   datetime tt[];
   ArrayResize(o, n); ArrayResize(h, n); ArrayResize(l, n); ArrayResize(c, n); ArrayResize(tt, n);
   int m = 0;
   for(int i = 0; i < n - 1; i++)            // r[n-1] is today's unfinished bar
     {
      MqlDateTime s; TimeToStruct(r[i].time, s);
      if(s.day_of_week == 0)                  // fold Sunday into Monday
        {
         if(i + 1 < n - 1)
           { r[i + 1].open = r[i].open; r[i + 1].high = MathMax(r[i + 1].high, r[i].high);
             r[i + 1].low = MathMin(r[i + 1].low, r[i].low); }
         continue;
        }
      o[m] = r[i].open; h[m] = r[i].high; l[m] = r[i].low; c[m] = r[i].close; tt[m] = r[i].time; m++;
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
   int last = m - 1;
   int cv = 0, ct = 0;
   for(int j = last - RANK_N; j < last; j++)
     { if(atrp[j] <= atrp[last]) cv++; if(er[j] <= er[last]) ct++; }
   g_vr = (double)cv / RANK_N;
   g_tr = (double)ct / RANK_N;
   double sma = 0;
   for(int j = last - SMA_N + 1; j <= last; j++) sma += c[j];
   g_sma = sma / SMA_N; g_cls = c[last]; g_atrp = atrp[last]; g_atr = atrp[last] * c[last];
   bool isTrend = g_tr >= 0.5, isVol = g_vr >= 0.5;
   g_reg  = isTrend ? (isVol ? "TV" : "TC") : (isVol ? "RV" : "RC");
   g_bias = g_cls > g_sma ? "UP" : "DOWN";
   g_regBar = tt[last];
   return true;
  }
string RegName(string r)
  {
   if(r == "TV") return "Trending & volatile";
   if(r == "TC") return "Trending & calm";
   if(r == "RV") return "Ranging & volatile";
   return "Ranging & calm";
  }
// grade of Asia_break today ("A", "B" or "")
string AsiaGrade() { return g_reg == "TC" ? "A" : (g_reg == "TV" ? "B" : ""); }

//--- drawing ---------------------------------------------------------
void Label(int row, string text, color clr)
  {
   string nm = PFX + "L" + IntegerToString(row);
   if(ObjectFind(0, nm) < 0)
     {
      ObjectCreate(0, nm, OBJ_LABEL, 0, 0, 0);
      ObjectSetInteger(0, nm, OBJPROP_CORNER, InpCorner);
      ObjectSetInteger(0, nm, OBJPROP_XDISTANCE, 10);
      ObjectSetInteger(0, nm, OBJPROP_FONTSIZE, InpFontSize);
      ObjectSetString(0, nm, OBJPROP_FONT, "Consolas");
      ObjectSetInteger(0, nm, OBJPROP_SELECTABLE, false);
     }
   ObjectSetInteger(0, nm, OBJPROP_YDISTANCE, 20 + row * (InpFontSize + 7));
   ObjectSetInteger(0, nm, OBJPROP_COLOR, clr);
   ObjectSetString(0, nm, OBJPROP_TEXT, text);
  }
void HLine(string id, datetime t1, datetime t2, double p, color clr, int style)
  {
   string nm = PFX + id;
   if(ObjectFind(0, nm) < 0) ObjectCreate(0, nm, OBJ_TREND, 0, t1, p, t2, p);
   ObjectMove(0, nm, 0, t1, p); ObjectMove(0, nm, 1, t2, p);
   ObjectSetInteger(0, nm, OBJPROP_COLOR, clr);
   ObjectSetInteger(0, nm, OBJPROP_STYLE, style);
   ObjectSetInteger(0, nm, OBJPROP_RAY_RIGHT, false);
   ObjectSetInteger(0, nm, OBJPROP_SELECTABLE, false);
  }
double Lots(double riskPct, double stopDist)
  {
   double cs = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_CONTRACT_SIZE);
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(stopDist <= 0 || cs <= 0 || step <= 0) return 0;
   double lots = AccountInfoDouble(ACCOUNT_EQUITY) * riskPct / 100.0 / (stopDist * cs);
   lots = MathFloor(lots / step) * step;
   return lots < SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN) ? 0 : lots;
  }

//--- main refresh ----------------------------------------------------
void Refresh()
  {
   datetime utc = UtcNow();
   int off = NYOffset(utc);
   datetime ny = utc + off, dxb = utc + 4 * 3600;
   MqlDateTime ns; TimeToStruct(ny, ns);
   datetime nyMid = ny - (ny % 86400);
   datetime asiaNY = (ns.hour >= 17) ? nyMid + 20 * 3600 : nyMid - 4 * 3600;  // 20:00 NY that opened this session
   datetime asiaUTC = asiaNY - off;
   datetime dS = asiaUTC + 4 * 3600;                 // Dubai = UTC + 4
   static datetime lastD0 = 0;
   datetime d0 = iTime(_Symbol, PERIOD_D1, 0);
   if(d0 != lastD0 && ComputeRegime()) lastD0 = d0;     // once per new D1 bar

   color rc = g_reg == "TV" ? clrOrange : g_reg == "TC" ? clrLime : g_reg == "RV" ? clrTomato : clrSilver;
   int row = 0;
   Label(row++, StringFormat("XAU REGIME PANEL  Dubai %s | NY %s %s", HM(dxb), HM(ny), off == -4 * 3600 ? "EDT" : "EST"), clrWhite);
   Label(row++, StringFormat("Regime %s  %s | bias %s (D1 %s)", g_reg, RegName(g_reg), g_bias, TimeToString(g_regBar, TIME_DATE)), rc);
   Label(row++, StringFormat("vol rank %.2f | trend rank %.2f | ATR20 %.1f (%.2f%%)", g_vr, g_tr, g_atr, g_atrp * 100), clrSilver);
   Label(row++, "Allowed today:", clrWhite);
   string side = g_bias + " only";
   if(g_reg == "TV")
     { Label(row++, StringFormat(" A  Wave-3 M15 pullback, %s, %.2f%% risk", side, InpRiskA), clrLime);
       Label(row++, StringFormat(" B  Asia breakout London KZ, %s, %.2f%%", side, InpRiskB), clrYellow); }
   else if(g_reg == "TC")
     { Label(row++, StringFormat(" A  Asia breakout London KZ, %s, %.2f%% risk", side, InpRiskA), clrLime);
       Label(row++, StringFormat(" B  Wave-3 M15 / PDH-PDL break / bias day, %s, %.2f%%", side, InpRiskB), clrYellow); }
   else if(g_reg == "RV")
       Label(row++, StringFormat(" B  Wave-3 M15 pullback, both ways, %.2f%%", InpRiskB), clrYellow);
   else
       Label(row++, " Nothing - NO EDGE in Ranging & calm. Stand aside.", clrTomato);

   Label(row++, StringFormat("Asia range %s-%s | London KZ %s-%s | NY open %s-%s Dubai",
         HM(dS), HM(dS + 4 * 3600), HM(dS + 6 * 3600), HM(dS + 9 * 3600), HM(dS + 12 * 3600), HM(dS + 15 * 3600)), clrSilver);
   Label(row++, StringFormat("News (no entries +/-10 min): %s, %s, %s Dubai | flat by %s Dubai",
         HM(dS + 12 * 3600 + 1800), HM(dS + 14 * 3600), HM(dS + 18 * 3600), HM(dS + 20 * 3600 + 59 * 60)), clrSilver);
   Label(row++, "Rules: max 2 trades/day | stop day at -2R or 3 losses | stop week at -4R", clrSilver);
   Label(row++, "       target 2R, stop to entry at 1R | skip if spread+$0.10 > 20% of stop", clrSilver);

   //--- Asia range and London-KZ breakout
   datetime aS = ToSrv(asiaUTC), aE = ToSrv(asiaUTC + 4 * 3600);
   datetime kS = ToSrv(asiaUTC + 6 * 3600), kE = ToSrv(asiaUTC + 9 * 3600), flat = ToSrv(asiaUTC + 21 * 3600 - 60);
   datetime srvNow = ToSrv(utc);
   string sig = "";
   if(srvNow >= aE)
     {
      double hi[], lo[];
      if(CopyHigh(_Symbol, PERIOD_M1, aS, aE - 1, hi) > 0 && CopyLow(_Symbol, PERIOD_M1, aS, aE - 1, lo) > 0)
        {
         double H = hi[ArrayMaximum(hi)], L = lo[ArrayMinimum(lo)], mid = (H + L) / 2;
         HLine("AH", aS, flat, H, clrDodgerBlue, STYLE_SOLID);
         HLine("AL", aS, flat, L, clrDodgerBlue, STYLE_SOLID);
         HLine("AM", aS, flat, mid, clrDodgerBlue, STYLE_DOT);
         sig = StringFormat("Asia H %.2f  L %.2f  mid %.2f", H, L, mid);
         MqlRates b[];
         ArraySetAsSeries(b, false);
         datetime kTo = (srvNow < kE ? srvNow : kE) - 1;
         int nb = (srvNow > kS) ? CopyRates(_Symbol, PERIOD_M5, kS, kTo, b) : 0;
         for(int i = 0; i < nb; i++)
           {
            if(b[i].time + 300 > srvNow) break;          // bar not closed yet
            int dir = b[i].close > H ? 1 : (b[i].close < L ? -1 : 0);
            if(dir == 0) continue;
            string g = AsiaGrade();
            bool withBias = (dir > 0) == (g_bias == "UP");
            double risk = MathAbs(b[i].close - mid), cost = SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID) + InpSlippage;
            bool sizeOk = risk >= 0.05 * g_atr && risk <= 0.5 * g_atr && cost <= 0.2 * risk;
            string dtxt = dir > 0 ? "LONG" : "SHORT";
            if(g != "" && withBias && sizeOk)
              {
               double lots = Lots(g == "A" ? InpRiskA : InpRiskB, risk);
               sig = StringFormat("ASIA BREAKOUT %s (%s) at %s Dubai: entry ~%.2f stop %.2f target %.2f lots %.2f",
                                  dtxt, g, HM(b[i].time - InpServerUTCOffset * 3600 + 4 * 3600), b[i].close, mid,
                                  b[i].close + dir * 2 * risk, lots);
               if(InpAlerts && g_alertDay != aS) { Alert(_Symbol, " ", sig); g_alertDay = aS; }
              }
            else
               sig = StringFormat("Asia breakout %s at %s - skip (%s)", dtxt, HM(b[i].time - InpServerUTCOffset * 3600 + 4 * 3600),
                                  g == "" ? "no edge in regime" : (!withBias ? "against bias" : "stop size/cost"));
            break;                                        // first breakout of the window only
           }
        }
     }
   else sig = StringFormat("Asia range forming until %s Dubai", HM(dS + 4 * 3600));
   Label(row++, sig, StringFind(sig, "ASIA BREAKOUT") == 0 ? clrLime : clrDodgerBlue);
   ChartRedraw();
  }

int OnInit()
  {
   EventSetTimer(5);
   ComputeRegime();
   Refresh();
   return(INIT_SUCCEEDED);
  }
void OnDeinit(const int reason) { EventKillTimer(); ObjectsDeleteAll(0, PFX); }
void OnTimer() { Refresh(); }
int OnCalculate(const int rates_total, const int prev_calculated, const datetime &time[], const double &open[],
                const double &high[], const double &low[], const double &close[], const long &tick_volume[],
                const long &volume[], const int &spread[])
  { return(rates_total); }
//+------------------------------------------------------------------+
