package tr.com.cagrivakti.widget;

import java.io.*;
import java.util.*;

final class CityPicker {
    final Map<String,String> cities = new LinkedHashMap<>();
    final Map<String,List<String>> districts = new HashMap<>();
    final Map<String,List<String>> groups = new HashMap<>();
    final List<String> root = new ArrayList<>();
    final Map<String,String> keywords = new LinkedHashMap<>();

    CityPicker(BufferedReader countries, BufferedReader rows) throws IOException {
        Map<String,String> labels = new LinkedHashMap<>();
        Map<String,List<String>> abroad = new HashMap<>();
        String line;
        while ((line=countries.readLine())!=null) {
            String[] f=line.split("\\|");
            labels.put(f[0], f[1]);
        }
        while ((line=rows.readLine())!=null) {
            String[] f=line.split("\\|");
            String name=f[2]+" · "+f[1];
            cities.put(name,line);
            keywords.put(name,normalize(name+" "+labels.getOrDefault(f[1],"Türkiye")+" "+f[0]));
            if (!f[1].equals("TR")) {
                abroad.computeIfAbsent(f[1], ignored -> new ArrayList<>()).add(name);
                continue;
            }
            int sep=f[2].indexOf(" › ");
            if (sep<0) root.add(name);
            else districts.computeIfAbsent(f[2].substring(0,sep)+" · TR", ignored -> new ArrayList<>()).add(name);
        }
        for (String code:labels.keySet()) {
            List<String> names=abroad.get(code);
            if (names==null) continue;
            String country=labels.get(code);
            if (names.size()==1) {
                String city=names.get(0);
                String label=city.substring(0,city.lastIndexOf(" · "))+" · "+country;
                cities.put(label,cities.get(city));
                root.add(label);
            } else {
                String label=country+"  ·  "+names.size()+" şehir  ›";
                root.add(label);
                groups.put(label,names);
            }
        }
    }

    List<String> results(String text) {
        String key=normalize(text);
        if (key.isEmpty()) return root;
        List<String> matches=new ArrayList<>();
        for (Map.Entry<String,String> e:keywords.entrySet())
            if (e.getValue().contains(key)) matches.add(e.getKey());
        return matches;
    }

    static String normalize(String s) {
        return java.text.Normalizer.normalize(s.toLowerCase(Locale.ROOT),java.text.Normalizer.Form.NFD)
                .replaceAll("\\p{M}","").replace('ı','i').replaceAll("[^a-z0-9]", "");
    }
}
