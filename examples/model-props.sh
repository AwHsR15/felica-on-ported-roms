# Magisk post-fs-data.sh fragment: report the stock model so the FeliCa server issues cards (error 5082 otherwise).
# Replace the values with your phone's stock ones (getprop on the stock ROM).
for p in ro.product ro.product.vendor ro.product.odm; do
  resetprop -n $p.model "motorola razr 50 ultra"
  resetprop -n $p.brand motorola
  resetprop -n $p.manufacturer motorola
done
