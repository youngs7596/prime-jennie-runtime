\pset footer off
create temp table cal as select price_date d, row_number() over (order by price_date) i from daily_prices where stock_code='069500' and price_date>='2026-08-01';
create temp table mr as select distinct on (score_date) score_date, run_id from daily_quant_scores where score_date >= '2026-10-12' and run_id like 'sr_%_0830_%' order by score_date, run_id;
create temp table x as
select q.score_date e0, case when q.score_date<='2026-10-27' then 'a_1012-1027' else 'b_1028-1119' end per,
 q.total_quant_score tot, q.momentum_score mom, q.quality_score qua, q.value_score val, q.technical_score tec, q.news_score nws, q.supply_demand_score sd, q.sector_momentum_score sec,
 (u5.close_price::float-u0.open_price)/u0.open_price*100 ret
from daily_quant_scores q join mr on mr.run_id=q.run_id
join cal c0 on c0.d=q.score_date join cal c5 on c5.i=c0.i+5
join daily_prices u0 on u0.stock_code=q.stock_code and u0.price_date=q.score_date and u0.open_price>0
join daily_prices u5 on u5.stock_code=q.stock_code and u5.price_date=c5.d;
create temp table rk as select e0, per,
 percent_rank() over w1 r_ret, percent_rank() over (partition by e0 order by tot) r_tot, percent_rank() over (partition by e0 order by mom) r_mom,
 percent_rank() over (partition by e0 order by qua) r_qua, percent_rank() over (partition by e0 order by val) r_val, percent_rank() over (partition by e0 order by tec) r_tec,
 percent_rank() over (partition by e0 order by nws) r_nws, percent_rank() over (partition by e0 order by sd) r_sd, percent_rank() over (partition by e0 order by sec) r_sec
from x window w1 as (partition by e0 order by ret);
create temp table ic as select e0, per, corr(r_tot,r_ret) tot, corr(r_mom,r_ret) mom, corr(r_qua,r_ret) qua, corr(r_val,r_ret) val, corr(r_tec,r_ret) tec, corr(r_nws,r_ret) nws, corr(r_sd,r_ret) sd, corr(r_sec,r_ret) sec from rk group by 1,2;
select coalesce(per,'all') per, count(*) days, round(avg(tot)::numeric,3) tot, round(avg(mom)::numeric,3) mom, round(avg(qua)::numeric,3) qua, round(avg(val)::numeric,3) val, round(avg(tec)::numeric,3) tec_excl, round(avg(nws)::numeric,3) nws, round(avg(sd)::numeric,3) sd, round(avg(sec)::numeric,3) sec
from ic group by rollup(per) order by 1;
-- t (날짜 평균, 겹침 무시)
select 't_all' k, round((avg(tot)/(stddev(tot)/sqrt(count(*))))::numeric,2) tot, round((avg(mom)/(stddev(mom)/sqrt(count(*))))::numeric,2) mom, round((avg(qua)/(stddev(qua)/sqrt(count(*))))::numeric,2) qua, round((avg(val)/(stddev(val)/sqrt(count(*))))::numeric,2) val, round((avg(tec)/(stddev(tec)/sqrt(count(*))))::numeric,2) tec, round((avg(nws)/(stddev(nws)/sqrt(count(*))))::numeric,2) nws, round((avg(sd)/(stddev(sd)/sqrt(count(*))))::numeric,2) sd, round((avg(sec)/(stddev(sec)/sqrt(count(*))))::numeric,2) sec from ic;
-- 선정 대 유니버스 점수 평균 (어느 부품이 선정을 끌고 가나)
select is_final_selected sel, count(*), round(avg(momentum_score)::numeric,1) mom, round(avg(quality_score)::numeric,1) qua, round(avg(value_score)::numeric,1) val, round(avg(news_score)::numeric,1) nws, round(avg(supply_demand_score)::numeric,1) sd, round(avg(sector_momentum_score)::numeric,1) sec
from daily_quant_scores q join mr on mr.run_id=q.run_id group by 1;
