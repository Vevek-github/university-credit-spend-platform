from pathlib import Path
import os ,json
from decimal import Decimal

# Format: CODE \t CARD_NUMBER \t TXN_REF \t BILLING_AMT \t CURRENCY \t MERCHANT
good_line = "T5\t4111990010000001\tREF-101\t125.50\tUSD\tAMAZON"
bad_line_short = "T5\t4111990010000001\tREF-BROKEN"
bad_line_amt = "T5\t4111990010000001\tREF-102\tN/A\tUSD\tDELTA AIR"

# columns 
cols = ['CODE' ,'CARD_NUMBER','TXN_REF', 'BILLING_AMT', 'CURRENCY' ,'MERCHANT']
col_datatypes = [str, int, str, Decimal, str, str]
col_n = len(cols)
'''
def parse_vcf(line_:str) -> list:
    new_list = []
    new_list = line_.split(sep="\t")
    output = None

    if len(new_list) != col_n:
        # Move to the quarintine
        return None 

    for val in range(0,col_n):
        new_list[val]= str.rstrip(str.lstrip(new_list[val]))
        
    #print(new_list)

    if new_list[0] != 'T5':
        return None

    int_indexes = []
    float_indexes = []
    string_indexes = []
    for i,ty in enumerate(col_datatypes):
        if col_datatypes[i] == 'int':
            int_indexes.append(i)
        elif col_datatypes[i] == 'Decimal':
            float_indexes.append(i)
        else:
            string_indexes.append(i)

    #print("int_indexes: ",int_indexes)
    #print("float_indexes: ",float_indexes)
    try:
        i = 0
        while i<col_n:
            if i in int_indexes:
                if(isinstance(int(new_list[i]),int)):
                    new_list[i]=int(new_list[i])
                    i+=1
                    continue
            if i in float_indexes:
                if(isinstance(Decimal(new_list[i]),Decimal)):
                    new_list[i]=Decimal(new_list[i])
                    i+=1
                    continue
            if i in string_indexes:
                if(isinstance(new_list[i],str)):
                    i+=1
                    continue
        payload = {
                    "card_number": new_list[1],
                    "txn_ref": new_list[2],
                    "billing_amount": new_list[3],
                    "currency": new_list[4],
                    "merchant": new_list[5]
                }
        output = json.dumps(payload, default=str)
        return output
    except Exception as e:
        #insert into quarintine
        print("broken row")
        print(e)
        output = None
        return output
    
    finally:
        print('-')
        
'''

def parse_vcf(line_: str) -> str | None:

    new_list = line_.split("\t")

    # 1. Validate column count
    if len(new_list) != col_n:
        print("Quarantine: Invalid column count")
        return None

    # 2. Strip whitespace
    new_list = [val.strip() for val in new_list]

    # 3. Validate transaction code
    if new_list[0] != 'T5':
        print("Quarantine: Invalid transaction code")
        return None

    try:
        # 4. Datatype conversion
        for i, dtype in enumerate(col_datatypes):
            new_list[i] = dtype(new_list[i])

        # 5. Build payload
        payload = {
            "card_number": new_list[1],
            "txn_ref": new_list[2],
            "billing_amount": new_list[3],
            "currency": new_list[4],
            "merchant": new_list[5]
        }

        return json.dumps(payload, default=str)

    except (ValueError, ArithmeticError) as e:
        print("Quarantine: Datatype conversion failed:", e)
        return None



for line_ in [good_line,bad_line_amt,bad_line_short]:
    print('---------------')
    print(parse_vcf(line_))

# --- Optimized Senior DE Solution (for reference) ---
# Key upgrades:
# 1. Keep CARD_NUMBER as str (never int, so leading zeros & formatting are preserved).
# 2. Validate Decimal with InvalidOperation and fail fast on non-finite values (NaN/Inf).
# 3. Return a dict (keep serialization separate from parsing) and use dict(zip(...)) to avoid manual indexing.
#
# from decimal import Decimal, InvalidOperation
#
# SCHEMA = [
#     ("code", str),
#     ("card_number", str),
#     ("txn_ref", str),
#     ("billing_amount", Decimal),
#     ("currency", str),
#     ("merchant", str),
# ]
#
# def parse_vcf_optimized(line_: str) -> dict | None:
#     parts = [col.strip() for col in line_.split("\t")]
#     if len(parts) != len(SCHEMA) or parts[0] != "T5":
#         return None
#     try:
#         record = {name: dtype(val) for (name, dtype), val in zip(SCHEMA, parts)}
#         if not record["billing_amount"].is_finite():
#             return None
#     except (InvalidOperation, ValueError):
#         return None
#     record.pop("code")
#     return record


