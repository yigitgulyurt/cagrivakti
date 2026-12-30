package tr.com.cagrivakti.widget;

import android.app.*;
import android.content.res.ColorStateList;
import android.graphics.drawable.*;
import android.view.*;
import android.widget.*;

final class Panels {
    static final int GOLD=0xffffd18a, MINT=0xff8adecb, INK=0xff09151e, WHITE=0xfff3f7fa, MUTED=0xffb3c8d2;
    static int dp(View v,int n){return Math.round(n*v.getResources().getDisplayMetrics().density);}
    static GradientDrawable surface(View v,int color,int radius){
        GradientDrawable g=new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp(v,radius));
        g.setStroke(1,0xff35505e);
        return g;
    }
    static LinearLayout column(Activity a){
        LinearLayout box=new LinearLayout(a);
        box.setOrientation(LinearLayout.VERTICAL);
        int p=dp(box,18);
        box.setPadding(p,p,p,p);
        return box;
    }
    static TextView text(LinearLayout box,String value,int size,int color){
        TextView t=new TextView(box.getContext());
        t.setText(value);
        t.setTextSize(size);
        t.setTextColor(color);
        t.setTypeface(t.getResources().getFont(color == MUTED ? R.font.ayca_regular : R.font.ayca_bold));
        t.setPadding(0,dp(t,5),0,dp(t,5));
        box.addView(t);
        return t;
    }
    static void style(TextView v,boolean primary){
        int p=dp(v,14);
        v.setAllCaps(false);
        v.setTextSize(16);
        v.setTextColor(primary?INK:WHITE);
        v.setMinHeight(dp(v,50));
        v.setGravity(Gravity.CENTER_VERTICAL|Gravity.START);
        v.setBackground(new RippleDrawable(ColorStateList.valueOf(0x339ce4d6),surface(v,primary?GOLD:0xff132b38,15),null));
        v.setPadding(p,dp(v,10),p,dp(v,10));
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);
        lp.topMargin=dp(v,7);
        v.setLayoutParams(lp);
        if(v instanceof CheckBox)((CheckBox)v).setButtonTintList(new ColorStateList(
            new int[][]{{-android.R.attr.state_enabled},{android.R.attr.state_checked},{}},new int[]{0xff536975,MINT,MUTED}));
    }
    static void row(LinearLayout box,String name,Runnable action){
        Button b=new Button(box.getContext());
        b.setText(name);
        style(b,false);
        b.setOnClickListener(v->action.run());
        box.addView(b);
    }
    static Dialog sheet(Activity a,String title,LinearLayout content,Runnable save){
        Dialog d=new Dialog(a);
        d.requestWindowFeature(Window.FEATURE_NO_TITLE);
        LinearLayout root=column(a);
        root.setBackground(surface(root,INK,24));
        text(root,title,23,WHITE);
        ScrollView scroll=new ScrollView(a);
        content.setPadding(0,0,0,dp(root,10));
        scroll.addView(content);
        root.addView(scroll,new LinearLayout.LayoutParams(-1,-2,1));
        LinearLayout actions=new LinearLayout(a);
        root.addView(actions);
        Button close=new Button(a);
        style(close,false);
        close.setGravity(Gravity.CENTER);
        close.setText(save==null?"Kapat":"Vazgeç");
        close.setOnClickListener(v->d.dismiss());
        actions.addView(close,new LinearLayout.LayoutParams(0,-2,1));
        if(save!=null){
            Button ok=new Button(a);
            style(ok,true);
            ok.setGravity(Gravity.CENTER);
            ok.setText("Kaydet");
            ok.setOnClickListener(v->{save.run();d.dismiss();});
            LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,-2,1);
            lp.leftMargin=dp(root,10);
            actions.addView(ok,lp);
        }
        d.setContentView(root);
        Window w=d.getWindow();
        w.setBackgroundDrawable(new ColorDrawable(0));
        w.setGravity(Gravity.BOTTOM);
        w.setDimAmount(.6f);
        w.setLayout(Math.min(dp(root,520),a.getResources().getDisplayMetrics().widthPixels),-2);
        return d;
    }
}
