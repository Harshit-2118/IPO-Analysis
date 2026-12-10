"""Extract gross-bid facts from a uniquely identified primary allotment notice.

PDF dependencies are optional and imported only by extraction. Offline audits use
committed canonical counts. Extraction is followed by rendered-table review.
"""
from datetime import datetime, time, timezone
from email.utils import parsedate_to_datetime
import hashlib
import re
import unicodedata
from zoneinfo import ZoneInfo


def normalized(value):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKC", str(value)).casefold())


def number(value):
    text = re.sub(r"[,\s*]", "", str(value or ""))
    if not re.fullmatch(r"\d+(?:\.\d+)?", text):
        raise ValueError(f"Unrecognized numeric source cell: {value!r}")
    return float(text)


def opening_date(text):
    """Accept both printed English date orders; reject conflicting actual dates."""
    values = re.findall(r"BID\s*/\s*(?:OFFER|ISSUE)\s*OPEN(?:ED|S)?\s*ON\s*:?\s*(?:[A-Z]+DAY\s*,?\s*)?([A-Z]+\s+\d{1,2},?\s+20\d{2}|\d{1,2}\s+[A-Z]+,?\s+20\d{2})", text, re.I)
    dates=set()
    for value in values:
        clean=re.sub(r"[,\s]+", " ", value).strip()
        dates.add(datetime.strptime(clean, "%d %B %Y" if clean[0].isdigit() else "%B %d %Y").date())
    if len(dates)!=1:raise ValueError("Opening date missing or ambiguous across source notices")
    return dates.pop()


def category_counts(rows, page, symbol):
    header = [normalized(cell) for cell in rows[0]]
    category = next(i for i, value in enumerate(header) if "categor" in value)
    applied = next(i for i, value in enumerate(header) if "shares" in value and "reserved" not in value and "availableforallocation" not in value)
    reserved = next(i for i, value in enumerate(header) if "reserved" in value or ("availableforallocation" in value and "prospectus" in value))
    multiple = next(i for i, value in enumerate(header) if "subscr" in value)
    parsed = []
    for row in rows[1:]:
        if not row[applied] or not row[reserved]:
            continue
        label = normalized(" ".join(str(cell or "") for cell in row[:category + 1]))
        is_total = "total" in label
        demand = None if is_total and str(row[applied] or '').strip() in {'','-'} else number(row[applied])
        allocation = number(row[reserved])
        reported = None if is_total and str(row[multiple] or '').strip() in {'','-'} else number(row[multiple])
        if demand is None:
            demand = sum(item['applied_shares'] for item in parsed)
        if demand != int(demand) or allocation != int(allocation) or allocation <= 0:
            raise ValueError("Non-integer or non-positive reserved share counts")
        if reported is not None and abs(demand / allocation - reported) > .025:
            raise ValueError("Printed subscription ratio contradicts primary counts")
        anchor = 'anchor' in label and not any(term in label for term in ['excluding','exanchor','including','inclusive','inclanchor'])
        role = "total" if "total" in label else "nii" if "noninstitution" in label else "retail" if "retail" in label else "anchor" if anchor else "qib" if "qualified" in label or "qib" in label else "other"
        parsed.append({"symbol": symbol, "role": role, "applied_shares": int(demand),
                       "reserved_shares": int(allocation), "reported_times": reported, "source_page": page})
        if is_total and str(row[applied] or '').strip() in {'','-'}:
            parsed[-1]['origin'] = 'derived sum of individually reported category applied shares; printed grand applied total absent'
    totals = [row for row in parsed if row["role"] == "total"]
    if len(totals) != 1:
        raise ValueError("Expected one primary grand total")
    parts = [row for row in parsed if row["role"] != "total"]
    for field in ["applied_shares", "reserved_shares"]:
        if sum(row[field] for row in parts) != totals[0][field]:
            raise ValueError("Primary category counts do not sum to the grand total")
    return parsed, parts, totals[0]


def subscription_summary(matches, symbol):
    """Ignore enclosing layout tables only when one complete summary reconciles."""
    valid=[];errors=[]
    for page,bbox,rows in matches:
        try:
            parsed=category_counts(rows,page,symbol)
            roles={r['role'] for r in parsed[1]}
            if not {'qib','nii','retail'}<=roles:raise ValueError('Incomplete subscription categories')
            valid.append((page,bbox,rows,parsed))
        except (ValueError,StopIteration,IndexError) as error:errors.append(str(error) or type(error).__name__)
    if len(valid)!=1:
        raise ValueError(f"Expected one reconciled primary subscription summary; found {len(valid)}; rejected: {errors}")
    return valid[0]


def validate_gross_definition(text):
    if not re.search(r"(?:before(?: technical)?|prior to)\s*rejections",text,re.I):
        raise ValueError('Gross pre-rejection subscription definition not established')
    if re.search(r'(?:before|prior to)\s*(?:technical\s*)?rejections\s*considering\s*only\s*valid\s*bids',text,re.I):
        raise ValueError('Gross subscription definition is ambiguous: considering only valid bids')


def initial_offer(text, classified_initial_offer=False):
    match=re.search(r"INITIAL\s*PUBLIC\s*(?:OFFER|ISSUE)",text,re.I)
    if match is None and classified_initial_offer:
        match=re.search(r"PUBLIC\s*OFFERING\s*OF\s*(?:UP\s*TO\s*)?[\d,]+\s*EQUITY\s*SHARES",text,re.I)
    if match is None:
        raise ValueError('Initial-offer description unavailable')
    return match


def extract_notice(path, item, metadata, render_dir=None, *, classified_initial_offer=False):
    import pdfplumber
    from pypdf import PdfReader
    symbol = item["symbol"]
    try:
        pages = [unicodedata.normalize("NFKC", re.sub(r"\s+", " ", page.extract_text())) for page in PdfReader(path).pages]
    except Exception:
        with pdfplumber.open(path) as document:
            pages = [unicodedata.normalize("NFKC", re.sub(r"\s+", " ", page.extract_text() or "")) for page in document.pages]
    text = " ".join(pages)
    company = re.sub(r"(?:limited|ltd)$", "", normalized(item["company"]))
    if company not in normalized(text):
        raise ValueError("Official company identity is absent from source document")
    validate_gross_definition(text)
    matches = []
    with pdfplumber.open(path) as document:
        for page_number, page in enumerate(document.pages, 1):
            for table in page.find_tables():
                rows = table.extract()
                header = normalized(" ".join(str(cell or "") for row in rows[:3] for cell in row))
                if ("reserved" in header or "availableforallocation" in header) and "subscrib" in header and "categor" in header:
                    matches.append((page_number, table.bbox, rows))
        page_number, bbox, rows, summary = subscription_summary(matches,symbol)
        if render_dir:
            document.pages[page_number-1].crop(bbox).to_image(resolution=150).save(render_dir / f"{symbol}_table.png")
    parsed, parts, total = summary
    initial=initial_offer(text,classified_initial_offer)
    description = text[initial.start():]
    price_match = re.search(r"FOR\s*CASH\s*AT\s*A(?:N)?\s*(?:OFFER\s*)?PRICE\s*OF\s*[^\d]{0,10}([\d,]+(?:\.\d+)?)", description, re.I)
    if price_match is None:
        raise ValueError("Final offer price unavailable")
    price = number(price_match.group(1))
    amount_match = re.search(r"AGGREGATING\s*(?:UP\s*)?(?:TO\s*)?[^\d]{0,10}([\d,]+(?:\.\d+)?)\s*[*^#†]*\s*(MILLION|LAKHS?|CRORES?)", description[price_match.end():], re.I)
    if amount_match is None:
        raise ValueError("Offer amount/units unavailable")
    amount, unit = number(amount_match.group(1)), amount_match.group(2).upper()
    amount_cr = amount / 10 if unit == "MILLION" else amount / 100 if unit.startswith("LAKH") else amount
    def page_at(offset):
        position=0
        for index,page_text in enumerate(pages,1):
            position+=len(page_text)+1
            if offset<position:return index
        raise ValueError('Source field offset is outside document pages')
    price_page=page_at(initial.start()+price_match.start())
    amount_page=page_at(initial.start()+price_match.end()+amount_match.start())
    if not any(row["role"] == "anchor" for row in parts) and amount_cr > total["reserved_shares"] * price / 1e7 * 1.02:
        start = re.search(r"bidding for Anchor Investor", text, re.I)
        paragraph = text[start.start():start.start()+1800] if start else ""
        applied = re.search(r"received.{0,500}?for\s*([\d,]+)\s*Equity Shares", paragraph, re.I)
        allocated = re.search(r"total of\s*([\d,]+)\s*(?:Equity\s*)?Shares\s*(?:were|was)?\s*allocated", paragraph, re.I)
        if applied is None or allocated is None:
            raise ValueError("Separate anchor component could not be reconciled")
        anchor = {"symbol": symbol, "role": "anchor", "applied_shares": int(number(applied.group(1))),
                  "reserved_shares": int(number(allocated.group(1))), "reported_times": None,
                  "source_page": page_number, "origin": "separate anchor paragraph"}
        if anchor['applied_shares']<anchor['reserved_shares']:
            raise ValueError('Recorded anchor demand is below allocated shares; primary correction required')
        total["role"] = "reported_net_total"
        total = {"symbol": symbol, "role": "total", "applied_shares": total["applied_shares"]+anchor["applied_shares"],
                 "reserved_shares": total["reserved_shares"]+anchor["reserved_shares"], "reported_times": None,
                 "source_page": page_number, "origin": "derived table plus anchor total"}
        parts.append(anchor);parsed.extend([anchor,total])
    if price <= 0 or abs(amount_cr/(total["reserved_shares"]*price/1e7)-1) > .02:
        raise ValueError("Published issue amount fails gross-share reconciliation")
    opening = opening_date(text)
    listing = datetime.fromisoformat(item["listing_date"]).date()
    zone = ZoneInfo("Asia/Kolkata")
    modified = parsedate_to_datetime(metadata["last_modified"]).astimezone(timezone.utc)
    asof = datetime.combine(modified.astimezone(zone).date(), time(23,59,59), zone)
    if not opening < modified.astimezone(zone).date() < listing or asof >= datetime.combine(listing,time(),zone):
        raise ValueError("Primary publication timing does not predate listing")
    def ratio(roles):
        subset = [r for r in parts if r["role"] in roles]
        if not subset:raise ValueError("Required subscription category unavailable")
        return sum(r["applied_shares"] for r in subset)/sum(r["reserved_shares"] for r in subset)
    result = {"symbol":symbol,"Company":item["company"],"ISIN":item["isin"],"Opening Date":opening.isoformat(),
              "Listing Date":listing.isoformat(),"Issue_Price":price,"Issue_Amount_Cr":amount_cr,
              "QIB_Subscription":ratio({"qib","anchor"}),"QIB_Ex_Anchor_Sensitivity":ratio({"qib"}),
              "NII_Subscription":ratio({"nii"}),"RII_Subscription":ratio({"retail"}),
              "Total_Subscription":total["applied_shares"]/total["reserved_shares"],
              "source_url":metadata["url"],"source_sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
              "source_last_modified_utc":modified.isoformat(),"prediction_asof_utc":asof.astimezone(timezone.utc).isoformat(),
              "observed_at":metadata["checked_utc"],"source_page":page_number,
              "pricing_source_page":price_page,"amount_source_page":amount_page,
              "definition":"gross pre-rejection bids; QIB includes anchor; total includes reservations"}
    return {"feature":result,"counts":parsed,"review_status":"extracted_pending_visual_review"}
