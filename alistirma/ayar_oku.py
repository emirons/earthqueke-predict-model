import yaml

with open("alistirma/ayarlar.yaml") as ayarlar:
    ayar = yaml.safe_load(ayarlar)

turkiye_esikler = ayar["turkiye"]["esikler"]

deprem1 = {"yer": "Istanbul", "buyukluk": "7.0", "derinlik": "8.6"}
deprem2 = {"yer": "Adana", "buyukluk": "2.3", "derinlik": "9.7"}
deprem3 = {"yer": "Antalya", "buyukluk": "4.6", "derinlik": "7.2"}
deprem4 = {"yer": "Konya", "buyukluk": "5.0", "derinlik": "5.6"}
deprem5 = {"yer": "Mugla", "buyukluk": "6.8", "derinlik": "10.4"}
depremler_list = [deprem1, deprem2, deprem3, deprem4, deprem5]


def buyukluk_oku(deprem):
    return float(deprem["buyukluk"])

def siniflandir(buyukluk):
    if buyukluk >=7 :
        return "buyuk"
    elif buyukluk >=5 :
        return "orta"
    elif buyukluk >= 3:
        return "kucuk"
    else:
        return "mikro"

def esik_etiketleri(buyukluk, num1, num2, num3):
    return{
        ">=" + str(num1): buyukluk >= num1,
        ">=" + str(num2): buyukluk >= num2,
        ">=" + str(num3): buyukluk >= num3
    }

for deprem in depremler_list:
    buyukluk = buyukluk_oku(deprem)
    sinif = siniflandir(buyukluk)
    kontroller = esik_etiketleri(buyukluk, turkiye_esikler[0], turkiye_esikler[1], turkiye_esikler[2])
    print(deprem["yer"], buyukluk, sinif, kontroller)
