extern void Py_InitializeEx(int);
extern int PyRun_SimpleStringFlags(const char*,void*);
__attribute__((visibility("default")))
int Java_tr_fototakip_mobile_Main_start(void *env, void *cls) {
 Py_InitializeEx(0);
 return PyRun_SimpleStringFlags("import boot; boot.run()",0);
}
