import time
import zipfile
import requests
import pandas as pd

ZIP_FILE = "학원교습소정보_2026년3월.zip"
OUTPUT_FILE = "test_geocoded_result.csv"
API_KEY = "558F99C6-ECC9-4B7C-A844-63A386CEE8BA"
VWORLD_URL = "https://api.vworld.kr/req/address"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Referer": "https://www.vworld.kr/"
}

def load_csv_from_zip(zip_path):
    with zipfile.ZipFile(zip_path, "r") as z:
        csv_files = [f for f in z.namelist() if f.lower().endswith(".csv")]
        with z.open(csv_files[0]) as f:
            for enc in ["cp949", "utf-8-sig", "euc-kr", "utf-8"]:
                try:
                    f.seek(0)
                    return pd.read_csv(f, encoding=enc, low_memory=False)
                except Exception:
                    continue
    raise ValueError("CSV 인코딩 오류")

def geocode_address(addr):
    params = {
        "service": "address",
        "request": "getcoord",
        "version": "2.0",
        "crs": "epsg:4326",
        "address": addr,
        "refine": "true",
        "simple": "false",
        "format": "json",
        "type": "road",
        "key": API_KEY,
    }
    try:
        resp = requests.get(VWORLD_URL, params=params, headers=HEADERS, timeout=10)
        if resp.status_code != 200:
            return addr, None, None, f"HTTP_{resp.status_code}"
        data = resp.json()
        status = data.get("response", {}).get("status")
        if status == "OK":
            point = data["response"]["result"]["point"]
            return addr, float(point["x"]), float(point["y"]), "OK"
        err = data.get("response", {}).get("error", {}).get("text", status)
        return addr, None, None, str(err)
    except Exception as e:
        return addr, None, None, f"EXCEPTION: {e}"

def main():
    df = load_csv_from_zip(ZIP_FILE)
    target = df[(df["시도교육청명"] == "경기도교육청") & (df["행정구역명"] == "화성시")].copy()
    target["도로명주소_clean"] = target["도로명주소"].astype(str).str.strip().str.replace(r"\s+", " ", regex=True)

    test_pattern = "동탄|반송동|석우동|능동|오산동|청계동|영천동|산척동|목동|신동|송동|장지동|방교동|금곡동|중동"
    test_df = target[
        target["도로명주소_clean"].str.contains(test_pattern, na=False) |
        target["도로명상세주소"].astype(str).str.contains(test_pattern, na=False)
    ].copy()

    unique_addrs = test_df["도로명주소_clean"].dropna().unique().tolist()
    print(f"고유 주소 {len(unique_addrs):,}건 순차 지오코딩 시작...")

    results = []
    for i, addr in enumerate(unique_addrs, 1):
        addr, x, y, status = geocode_address(addr)
        results.append({"도로명주소_clean": addr, "경도_x": x, "위도_y": y, "상태": status})
        if i == 1:
            print(f"첫 번째 테스트 결과: {addr} -> {status}")
        if i % 50 == 0 or i == len(unique_addrs):
            print(f"진행률: {i}/{len(unique_addrs)} ({i/len(unique_addrs)*100:.1f}%)")
        time.sleep(0.15)

    coord_df = pd.DataFrame(results)
    final_df = test_df.merge(coord_df, on="도로명주소_clean", how="left").drop(columns=["도로명주소_clean"])
    final_df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    ok_cnt = (final_df["상태"] == "OK").sum()
    print(f"완료! 성공: {ok_cnt:,} / {len(final_df):,}건")

if __name__ == "__main__":
    main()
