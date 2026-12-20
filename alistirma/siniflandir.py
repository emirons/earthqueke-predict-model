deprem1 = {"yer": "Istanbul", "buyukluk": "7.0", "derinlik": "8.6"}
deprem2 = {"yer": "Adana", "buyukluk": "2.3", "derinlik": "9.7"}
deprem3 = {"yer": "Antalya", "buyukluk": "4.6", "derinlik": "7.2"}
deprem4 = {"yer": "Konya", "buyukluk": "5.0", "derinlik": "5.6"}
deprem5 = {"yer": "Mugla", "buyukluk": "6.8", "derinlik": "10.4"}
depremler_list = [deprem1, deprem2, deprem3, deprem4, deprem5]

sayac = 0
for deprem in depremler_list:
    num_depremler = float(deprem["buyukluk"])
    if num_depremler >= 7:
        print("buyuk", deprem)
    elif 5 <= num_depremler < 7:
        print("orta", deprem)
    elif 3 <= num_depremler <5:
        print("kucuk", deprem)
    else:
        print("mikro", deprem)

    if num_depremler >= 5:
        sayac = sayac + 1

print("5'ten buyuk depremlerin sayisi:", sayac)