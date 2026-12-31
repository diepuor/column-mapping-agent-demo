"""Creates the fourth made-up client file (telecom tower leases). All data is fictional.

It writes only client D and refuses to overwrite it. Files A to C are never touched.
"""
from make_samples import A_HEADERS, B_HEADERS, C_HEADERS, SAMPLES, day, valid_land, write_excel

PATH = SAMPLES / "client_d_tower_demo.xlsx"

HEADERS = ["Site Ref", "Job Code", "Lease No.", "Tracking #", "Folio", "Program Name", "Instrument", "Standing",
           "Executed On", "Commences", "Lapses", "Grantor", "Grantor Tel", "Parcel Location", "Compound (ha)",
           "Field Tech", "Tower Height (m)", "Renewal Reminder"]

# The three plain numbers after the signing date are days counted from it: start, end, and reminder before the end.
ROWS = [
    ("CT-0412", "J-7731", "L-5520", 88041, "2004-118", "Prairie Signal Build", "Lease", "Signed", "2024-01-18", 14, 3667, "Ada Sampleford", "825-555-0141", "NE-7-24-1-W5", 0.04, "Tech 1", 45, 180),
    ("CT-0413", "J-7731", "L-5521", 88057, "2004-119", "Prairie Signal Build", "Lease", "Signed", "2024-02-06", 23, 3676, "Boris Mockridge", "825-555-0142", "SW-18-24-1-W5", 0.05, "Tech 1", 45, 180),
    ("CT-0418", "J-7731", "L-5534", 88102, "2006-027", "Prairie Signal Build", "Easement", "Signed", "2024-03-11", 20, 7325, "Cora Fauxwell", "825-555-0143", "4-19-24-1-W5", 0.02, "Tech 2", 60, 365),
    ("CT-0422", "J-7731", "L-5540", 88140, "2006-031", "Prairie Signal Build", "Option", "Expired", "2023-04-03", 0, 365, "Dmitri Notaperson", "825-555-0144", "NW-30-24-1-W5", 0.04, "Tech 2", None, 60),
    ("CT-0507", "J-8102", "L-5602", 88215, "2009-204", "Foothill Coverage", "Lease", "Signed", "2024-04-22", 39, 3691, "Edith Pretendson", "825-555-0145", "12-5-31-4-W5", 0.06, "Tech 3", 75, 180),
    ("CT-0508", "J-8102", "L-5603", 88231, "2009-205", "Foothill Coverage", "Lease", "Draft", None, None, None, "Felix Invented", "825-555-0146", "SE-8-31-4-W5", 0.05, "Tech 3", 75, None),
    ("CT-0511", "J-8102", "L-5611", 88298, "2011-046", "Foothill Coverage", "Right of Way", "Signed", "2024-05-30", 32, 9131, "Greta Fablewood", "825-555-0147", "9-17-31-4-W5", 0.03, "Tech 1", 30, 365),
    ("CT-0515", "J-8102", "L-5619", 88340, "2011-052", "Foothill Coverage", "Lease", "Signed", "2024-06-17", 14, 3665, "Hollis Unperson", "825-555-0148", "NE-20-31-4-W5", 0.05, "Tech 2", 60, 180),
    ("CT-0603", "J-8450", "L-5702", 88412, "2015-310", "Lakeshore Relay", "Lease", "Signed", "2024-07-09", 23, 3675, "Ines Madeupton", "825-555-0149", "6-2-55-12-W5", 0.04, "Tech 3", 90, 180),
    ("CT-0604", "J-8450", "L-5703", 88430, "2015-311", "Lakeshore Relay", "Purchase", "Signed", "2024-08-14", 33, None, "Jonah Placeton", "825-555-0150", "SW-11-55-12-W5", 0.4, "Tech 3", 90, None),
    ("CT-0609", "J-8450", "L-5715", 88501, "2018-009", "Lakeshore Relay", "Easement", "Cancelled", "2024-09-05", 26, 7331, "Kira Testwick", "825-555-0151", "15-14-55-12-W5", 0.02, "Tech 1", None, 365),
    ("CT-0612", "J-8450", "L-5722", 88566, "2018-014", "Lakeshore Relay", "Lease", "Signed", "2024-10-28", 35, 3687, "Lorne Dummett", "825-555-0152", "NW-23-55-12-W5", 0.05, "Tech 2", 45, 180),
    ("CT-0615", "J-8450", "L-5730", 88610, "2019-102", "Lakeshore Relay", "Lease", "Draft", None, None, None, "Mabel Fictitious", "825-555-0153", "3-26-55-12-W5", 0.04, "Tech 2", 45, None),
]


def rows():
    """Turn the day counts into real dates."""
    return [[*r[:8], day(r[8], 0), day(r[8], r[9]), day(r[8], r[10]), *r[11:17],
             day(day(r[8], r[10]) and day(r[8], r[10]).isoformat(), r[17] and -r[17])] for r in ROWS]


if __name__ == "__main__":
    if PATH.exists():
        raise SystemExit(f"{PATH.name} already exists, left alone.")
    built = rows()
    assert len(built) == 13 and len(HEADERS) == 18 and all(len(row) == len(HEADERS) for row in built)
    assert not set(HEADERS) & {*A_HEADERS, *B_HEADERS, *C_HEADERS}
    assert all(valid_land(row[HEADERS.index("Parcel Location")]) for row in built)
    write_excel(PATH, None, HEADERS, built)
    print(f"Created samples/{PATH.name}: {len(built)} rows, {len(HEADERS)} columns")
