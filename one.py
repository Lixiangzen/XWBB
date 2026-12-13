import os
import shutil

# 获取当前脚本所在目录
current_dir = os.path.dirname(__file__)
appdata_path = os.environ["APPDATA"]
# 源图片和py放同一个目录
source_img = os.path.join(current_dir, "Banner02.png")
target_img = os.path.join(appdata_path, r"Seewo\EasiNote5\Resources\Banner\Banner.png")

def replace_and_set_readonly(src, dst):
    if not os.path.exists(src):
        print("源文件不存在，退出")
        return False
    
    dst_folder = os.path.dirname(dst)
    if not os.path.isdir(dst_folder):
        print("目标文件夹不存在！", dst_folder)
        return False
    
    # 如果目标文件存在，先去掉只读属性，才能覆盖
    if os.path.exists(dst):
        print("正在取消目标文件只读属性")
        os.system(f'attrib -r "{dst}"')

    print("开始复制替换图片")
    shutil.copy2(src, dst)

    print("设置文件为只读")
    cmd = f'attrib +r "{dst}"'
    result = os.system(cmd)

    if result == 0:
        print("✅替换成功，已设置只读")
    else:
        print("❌设置只读失败")

replace_and_set_readonly(source_img, target_img)
