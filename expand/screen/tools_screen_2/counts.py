from val import *
import urllib.parse
names=["oxycodone","estradiol","glipizide","zolpidem","lamotrigine","alprazolam","citalopram","pregabalin","clonazepam","azithromycin","pravastatin","valsartan","ezetimibe","diclofenac","norethindrone and ethinyl estradiol","propranolol","latanoprost","atenolol","lisdexamfetamine","doxycycline","amoxicillin and clavulanate potassium","lisinopril and hydrochlorothiazide","lorazepam","fluticasone propionate and salmeterol","celecoxib","finasteride","quetiapine","clonidine","aripiprazole","cephalexin","alendronate","topiramate","tizanidine","dapagliflozin","oxycodone and acetaminophen","losartan potassium and hydrochlorothiazide","olmesartan","testosterone","amitriptyline","folic acid","rivaroxaban","fenofibrate","triamcinolone","paroxetine"]
for n in names:
    j=jget("https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?pagesize=100&drug_name="+urllib.parse.quote(n))
    m=j['metadata'] if j else {}
    print(f"{n}\t{m.get('total_elements')}\t{m.get('total_pages')}",flush=True)
