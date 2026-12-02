"""Approximate coordinates (locality centroids, ±2 km) of Tamil Nadu Uzhavar Sandhai / APMC markets in
the training data. Used only to choose the nearest reference market for a farmer. Unknown markets fall
back to the district centroid (flagged as such in markets.json)."""

MARKET_COORDS = {
    # Coimbatore district
    "Singanallur(Uzhavar Sandhai)": (10.999, 77.032), "RSPuram(Uzhavar Sandhai)": (11.009, 76.951),
    "Pollachi(Uzhavar Sandhai)": (10.659, 77.008), "Vadavalli(Uzhavar Sandhai)": (11.025, 76.903),
    "Sundarapuram(Uzhavar Sandhai)": (10.958, 76.972), "Mettupalayam(Uzhavar Sandhai)": (11.299, 76.935),
    "Sulur(Uzhavar Sandhai)": (11.025, 77.126), "Kurichi(Uzhavar Sandhai)": (10.962, 76.962),
    "Udumalpet": (10.585, 77.248), "Udumalpet APMC": (10.585, 77.248),
    # Madurai district
    "Anna nagar(Uzhavar Sandhai)": (9.921, 78.143), "Chokkikulam(Uzhavar Sandhai)": (9.936, 78.135),
    "Anaiyur(Uzhavar Sandhai)": (9.962, 78.113), "Thirumangalam(Uzhavar Sandhai)": (9.823, 77.984),
    "Melur(Uzhavar Sandhai)": (10.032, 78.338), "Palanganatham(Uzhavar Sandhai)": (9.902, 78.100),
    "Usilampatti(Uzhavar Sandhai)": (9.966, 77.790), "Usilampatty": (9.966, 77.790),
    # Salem district
    "Hasthampatti(Uzhavar Sandhai)": (11.672, 78.160), "Attayampatti(Uzhavar Sandhai)": (11.531, 78.052),
    "Ammapet(Uzhavar Sandhai)": (11.658, 78.181), "Sooramangalam(Uzhavar Sandhai)": (11.672, 78.128),
    "Jalagandapuram(Uzhavar Sandhai)": (11.700, 77.877), "Thathakapatti(Uzhavar Sandhai)": (11.640, 78.160),
    "Elampillai(Uzhavar Sandhai)": (11.603, 78.006), "Edapadi (Uzhavar Sandhai)": (11.584, 77.836),
    "Mettur(Uzhavar Sandhai)": (11.786, 77.801), "Thammampatti (Uzhavar Sandhai)": (11.438, 78.483),
    "Athur(Uzhavar Sandhai)": (11.597, 78.598),
    # Dindigul district
    "Chinnalapatti(Uzhavar Sandhai)": (10.284, 77.913), "Dindigul(Uzhavar Sandhai)": (10.364, 77.975),
    "Palani(Uzhavar Sandhai)": (10.450, 77.520), "Vedasanthur(Uzhavar Sandhai)": (10.531, 77.950),
    "Kodaikkanal(Uzhavar Sandhai)": (10.238, 77.489), "Oddanchatram": (10.486, 77.747),
}

DISTRICT_CENTROIDS = {
    "Coimbatore": (11.017, 76.956), "Madurai": (9.925, 78.120), "Salem": (11.664, 78.146),
    "Dindigul": (10.362, 77.970),
}
