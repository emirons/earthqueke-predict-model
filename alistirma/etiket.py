deprem1 = {"yer": "Istanbul", "buyukluk": "7.0", "derinlik": "8.6"}
deprem2 = {"yer": "Adana", "buyukluk": "2.3", "derinlik": "9.7"}
deprem3 = {"yer": "Antalya", "buyukluk": "4.6", "derinlik": "7.2"}
deprem4 = {"yer": "Konya", "buyukluk": "5.0", "derinlik": "5.6"}
deprem5 = {"yer": "Mugla", "buyukluk": "6.8", "derinlik": "10.4"}
depremler_list = [deprem1, deprem2, deprem3, deprem4, deprem5]


def buyukluk_oku(deprem):
    return float(deprem["buyukluk"])

depremin_buyuklugu = buyukluk_oku(deprem3)
deprem_buyukluk_tipi = type(depremin_buyuklugu)

print("depremin buyuklugu:", depremin_buyuklugu)
print("depremin buyukluk tipi", deprem_buyukluk_tipi)

def siniflandir(sayi):
        if depremin_buyuklugu >= sayi:
              return "buyuk"
        elif sayi//2 <= depremin_buyuklugu < sayi:
              return "orta"
        else:
              return "kucuk"
        
              
deprem_buyukluk_olcek = siniflandir(5)

print("Depremin Buyukluk Olcegi:", deprem_buyukluk_olcek)


def esik_etiketleri(num1, num2, num3):
    check_esik1 = depremin_buyuklugu >= num1
    check_esik2 = depremin_buyuklugu >= num2
    check_esik3 = depremin_buyuklugu >= num3
    return check_esik1, check_esik2, check_esik3

etiketler = esik_etiketleri(3,4,5)

print( "Deprem 2 icin Esik Etiketleri:", etiketler)

