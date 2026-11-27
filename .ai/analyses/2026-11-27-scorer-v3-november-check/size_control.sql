\pset footer off
create temp table cal as select price_date d, row_number() over (order by price_date) i from daily_prices where stock_code='069500' and price_date>='2026-08-01';
create temp table mr as select distinct on (score_date) score_date, run_id from daily_quant_scores where score_date >= '2026-10-12' and run_id like 'sr_%_0830_%' order by score_date, run_id;
create temp table x as
select q.score_date e0, case when q.score_date<='2026-10-27' then 'a' else 'b' end per, q.is_final_selected sel, q.quality_score qua, m.market_cap mc,
 (u5.close_price::float-u0.open_price)/u0.open_price*100 ret
from daily_quant_scores q join mr on mr.run_id=q.run_id join stock_masters m on m.stock_code=q.stock_code
join cal c0 on c0.d=q.score_date join cal c5 on c5.i=c0.i+5
join daily_prices u0 on u0.stock_code=q.stock_code and u0.price_date=q.score_date and u0.open_price>0
join daily_prices u5 on u5.stock_code=q.stock_code and u5.price_date=c5.d;
create temp table y as select x.*, ntile(3) over (partition by e0 order by mc) sz, ntile(3) over (partition by e0 order by qua) qt, ret - avg(ret) over (partition by e0) ex from x;
-- 시총 3분위별 초과수익과 선정 비중
select per, sz, count(*) n, round(avg(ex)::numeric,2) ex, round(100.0*avg(sel::int),1) sel_rate from y group by 1,2 order by 1,2;
-- 시총 통제: 같은 시총 3분위 안에서 품질 3분위
select per, qt, round(avg(ex - avg_sz)::numeric,2) ex_in_size from (select y.*, avg(ex) over (partition by e0, sz) avg_sz from y) z group by 1,2 order by 1,2;
-- 선정분을 같은 날·같은 시총 3분위 평균과 비교
select per, count(*) n, round(avg(ex - avg_sz)::numeric,2) sel_vs_size from (select y.*, avg(ex) over (partition by e0, sz) avg_sz from y) z where sel group by 1 order by 1;
