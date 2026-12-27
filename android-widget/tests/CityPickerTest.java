package tr.com.cagrivakti.widget;

import java.nio.file.*;
import java.util.*;

public class CityPickerTest {
    public static void main(String[] args) throws Exception {
        Path assets=Paths.get("android-widget/assets");
        CityPicker picker=new CityPicker(Files.newBufferedReader(assets.resolve("countries.txt")),
                                         Files.newBufferedReader(assets.resolve("cities.txt")));
        Set<String> rows=new HashSet<>();
        for(String label:picker.root) {
            List<String> children=picker.groups.getOrDefault(label,Collections.singletonList(label));
            for(String child:children) {
                String row=picker.cities.get(child);
                if(row==null || !rows.add(row)) throw new AssertionError(child);
            }
        }
        assert rows.size()==423;
        assert picker.root.size()==322 && picker.groups.size()==37;
        assert picker.results("almanya").size()==3;
        assert picker.results("biskek").size()==1;
        assert picker.districts.get("Ankara · TR").size()==25;
        assert picker.results("İskilip").size()==1;
        System.out.println("City picker OK");
    }
}
