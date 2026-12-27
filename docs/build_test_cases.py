"""Builds docs/test_cases.csv. Result columns reflect the recorded runs in docs/evidence/."""
import csv
from pathlib import Path

# id, title, area, technique, steps, expected, priority, pytest(Y/N), postman(Y/N), result, defect
T = [
 ("TC-001","Health endpoint returns ok","Platform","Smoke","GET /health","200 and {status: ok}","P1","Y","Y","Pass",""),
 ("TC-002","Create seller with valid data","Sellers","Equivalence (valid)","POST /sellers name+email","200, id assigned, fields echoed","P1","Y","Y","Pass",""),
 ("TC-003","Get unknown seller","Sellers","Negative","GET /sellers/999999","404","P2","Y","Y","Pass",""),
 ("TC-004","Create seller missing email","Sellers","Equivalence (invalid)","POST /sellers without email","422","P2","Y","Y","Pass",""),
 ("TC-005","Create product matches response schema","Products","Equivalence (valid)","POST /products valid body","200, all 5 fields with correct types","P1","Y","Y","Pass",""),
 ("TC-006","Get unknown product","Products","Negative","GET /products/999999","404","P2","Y","Y","Pass",""),
 ("TC-007","Price of wrong data type","Products","Equivalence (invalid)","POST /products price='free'","422","P2","Y","Y","Pass",""),
 ("TC-008","Search by exact name","Products","Equivalence (valid)","GET /products/search?name=Laptop","Only matching product returned","P1","Y","Y","Pass",""),
 ("TC-009","Search with no match","Products","Boundary (empty result)","GET /products/search?name=Nothing","200 and []","P2","Y","Y","Pass",""),
 ("TC-010","page_size above maximum (101)","Products","Boundary value","GET /products?page_size=101","422","P2","Y","Y","Pass",""),
 ("TC-011","page below minimum (0)","Products","Boundary value","GET /products?page=0","422","P2","Y","Y","Pass",""),
 ("TC-012","Negative price or stock rejected (-1, -5, -0.01)","Products","Boundary value","POST /products with negative price/stock","400 or 422","P1","Y","Y","Fail","BUG-001"),
 ("TC-013","First page starts at first product","Products","Boundary value","Create 15 products; GET /products?page=1&page_size=10","ids 1..10","P1","Y","Y","Fail","BUG-002"),
 ("TC-014","Pages do not overlap and cover all rows","Products","Boundary value","GET page 1 and page 2 (size 10, 15 rows)","Union = ids 1..15, no overlap","P1","Y","N","Fail","BUG-002"),
 ("TC-015","Search resists SQL injection","Security","Negative / security","GET /products/search?name=' OR '1'='1","200 and [] (treated as literal text)","P1","Y","Y","Fail","BUG-003"),
 ("TC-016","Place valid order","Orders","Equivalence (valid)","POST /orders qty 2","200, status PLACED","P1","Y","Y","Pass",""),
 ("TC-017","Order decrements stock","Orders","State check","Order qty 2 on stock 5; GET product","stock = 3","P1","Y","Y","Pass",""),
 ("TC-018","Order for unknown product","Orders","Negative","POST /orders product_id 999999","404","P2","Y","Y","Pass",""),
 ("TC-019","Get order by id","Orders","Equivalence (valid)","GET /orders/{id}","200 and same id","P2","Y","Y","Pass",""),
 ("TC-020","Get unknown order","Orders","Negative","GET /orders/999999","404","P2","Y","Y","Pass",""),
 ("TC-021","Sequential retry with same idempotency key","Orders","Idempotency","POST same body+key twice","Same order id; stock charged once","P1","Y","N","Pass",""),
 ("TC-022","Quantity must be positive (0, -3)","Orders","Boundary value","POST /orders qty 0 and -3","400 or 422","P1","Y","Y","Fail","BUG-004"),
 ("TC-023","Cannot order more than stock","Orders","Boundary value","Stock 2, order qty 5","Rejected; stock stays >= 0","P1","Y","Y","Fail","BUG-004"),
 ("TC-024","Concurrent orders do not oversell","Orders","Concurrency","10 threads buy 1 unit each of stock 3","<= 3 succeed; stock >= 0","P1","Y","N","Fail","BUG-005"),
 ("TC-025","/orders/today excludes yesterday (IST 02:00)","Orders","Time / timezone","Freeze clock 02:00 IST; yesterday's order exists","[] returned","P2","Y","N","Fail","BUG-006"),
 ("TC-026","Concurrent retries with same key create one order","Orders","Idempotency / concurrency","5 threads POST same key","Exactly 1 distinct order id","P1","Y","N","Fail","BUG-007"),
 ("TC-027","Idempotency survives restart","Orders","Idempotency / resilience","POST key, clear in-memory cache, POST again","Same order id","P2","Y","N","Fail","BUG-007"),
 ("TC-028","Filter orders by seller","Orders","Equivalence + data setup","Seller 2 owns product id 3; order it; GET /orders?seller_id=2","1 order returned","P1","Y","Y","Fail","BUG-008"),
 ("TC-029","List orders without filter returns all","Orders","Equivalence (valid)","3 orders; GET /orders","3 returned","P2","Y","N","Pass",""),
 ("TC-030","SQL reconciliation: initial - ordered = current stock","Data integrity","SQL check","Run sql/integrity_checks.sql CHK-06 after concurrent orders","0 rows","P1","N","N","Fail","BUG-004, BUG-005"),
]

cols = ["ID","Title","Area","Technique","Steps","Expected result","Priority","Automated in pytest","Run in Postman","Result (recorded run)","Defect"]
out = Path(__file__).with_name("test_cases.csv")
with out.open("w", newline="") as f:
    w = csv.writer(f); w.writerow(cols); w.writerows(T)

n = len(T)
print("total test cases:", n)
print("automated in pytest:", sum(r[7]=="Y" for r in T))
print("run in Postman:", sum(r[8]=="Y" for r in T))
print("pass:", sum(r[9]=="Pass" for r in T), "fail:", sum(r[9]=="Fail" for r in T))
print("distinct defects:", sorted({d.strip() for r in T for d in r[10].split(",") if d.strip()}))
